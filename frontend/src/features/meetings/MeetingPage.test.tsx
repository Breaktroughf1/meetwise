import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../../App'
import { ApiError } from '../../lib/api'
import { meetingFixture, transcriptFixture } from '../../test/fixtures'
import { renderApp } from '../../test/render'
import { fakeSession, setSession } from '../../test/supabaseMock'

vi.mock('../../lib/supabase', async () => {
  const { authMock } = await import('../../test/supabaseMock')
  return { supabase: { auth: authMock } }
})

const api = vi.hoisted(() => ({
  getMeeting: vi.fn(),
  getMeetingStatus: vi.fn(),
  getTranscript: vi.fn(),
  retryMeeting: vi.fn(),
  regenerateMeeting: vi.fn(),
}))
vi.mock('../../lib/api', async (orig) => ({
  ...(await orig<typeof import('../../lib/api')>()),
  ...api,
}))

beforeEach(() => {
  vi.clearAllMocks()
  setSession(fakeSession)
  api.getTranscript.mockResolvedValue(transcriptFixture)
})

test('shows the processing stepper while transcribing', async () => {
  api.getMeeting.mockResolvedValue(meetingFixture({ status: 'transcribing', analysis: null }))
  api.getMeetingStatus.mockResolvedValue({
    status: 'transcribing', stage: 'transcribing', error_code: null, error_message: null,
    progress: 40, attempts: 0,
  })
  renderApp(<App />, '/meetings/m1')
  const steps = await screen.findByRole('list', { name: 'Processing steps' })
  expect(within(steps).getByText('(in progress)').parentElement).toHaveTextContent('Transcribing')
  expect(within(steps).getByText('Uploaded')).toHaveTextContent('done')
  expect(screen.getByText(/This page updates automatically/)).toBeInTheDocument()
})

test('failed meeting shows the FSD message and Retry works', async () => {
  api.getMeeting.mockResolvedValue(
    meetingFixture({ status: 'failed', analysis: null, error_code: 'E-STT-01', error_stage: 'transcribing',
      error_message: 'Transcription failed because of a service problem.' }),
  )
  api.getMeetingStatus.mockResolvedValue({
    status: 'failed', stage: 'transcribing', error_code: 'E-STT-01',
    error_message: 'Transcription failed because of a service problem.', progress: 100, attempts: 0,
  })
  api.retryMeeting.mockResolvedValue({
    status: 'uploaded', stage: 'uploaded', error_code: null, error_message: null, progress: 10, attempts: 1,
  })
  const user = userEvent.setup()
  renderApp(<App />, '/meetings/m1')
  expect(await screen.findByRole('alert')).toHaveTextContent('Transcription failed because of a service problem.')
  await user.click(screen.getByRole('button', { name: 'Retry' }))
  expect(api.retryMeeting).toHaveBeenCalledWith('m1')
})

test('completed meeting shows banner, notes, evidence and Not specified', async () => {
  api.getMeeting.mockResolvedValue(meetingFixture())
  renderApp(<App />, '/meetings/m1')
  expect(await screen.findByText(/AI-generated notes may contain errors/)).toBeInTheDocument()
  for (const name of ['Overview', 'Key points', 'Decisions', 'Action items', 'Open questions']) {
    expect(screen.getByRole('heading', { name })).toBeInTheDocument()
  }
  expect(screen.getByText('“Final answer: Supabase.”')).toBeInTheDocument()
  expect(screen.getAllByText('Not specified').length).toBeGreaterThan(0)
  expect(screen.getAllByText('Needs review').length).toBeGreaterThan(0)
  expect(api.getMeetingStatus).not.toHaveBeenCalled() // no polling once completed
})

test('evidence link opens the transcript at that segment', async () => {
  api.getMeeting.mockResolvedValue(meetingFixture())
  const user = userEvent.setup()
  renderApp(<App />, '/meetings/m1')
  await user.click(await screen.findByRole('button', { name: 'Show in transcript at 00:48' }))
  expect(screen.getByRole('tab', { name: 'Transcript' })).toHaveAttribute('aria-selected', 'true')
  const seg = await screen.findByText('Final answer: Supabase.')
  expect(seg.closest('li')).toHaveAttribute('data-highlighted', 'true')
})

test('transcript search highlights matches', async () => {
  api.getMeeting.mockResolvedValue(meetingFixture())
  const user = userEvent.setup()
  renderApp(<App />, '/meetings/m1')
  await user.click(await screen.findByRole('tab', { name: 'Transcript' }))
  await user.type(await screen.findByLabelText('Search transcript'), 'supabase')
  expect(screen.getByText('1 match')).toBeInTheDocument()
  expect(document.querySelector('mark')).toHaveTextContent('Supabase')
})

test('unknown or foreign meeting shows not found', async () => {
  api.getMeeting.mockRejectedValue(new ApiError(404, 'E-GEN-02', "We couldn't find that."))
  renderApp(<App />, '/meetings/nope')
  expect(await screen.findByRole('heading', { name: "We couldn't find that." })).toBeInTheDocument()
})

test('Regenerate warns first, then starts a new analysis (AI-11)', async () => {
  api.getMeeting.mockResolvedValue(meetingFixture())
  api.regenerateMeeting.mockResolvedValue({
    status: 'analyzing', stage: 'analyzing', error_code: null, error_message: null, progress: 70, attempts: 0,
  })
  api.getMeetingStatus.mockResolvedValue({
    status: 'analyzing', stage: 'analyzing', error_code: null, error_message: null, progress: 70, attempts: 0,
  })
  const user = userEvent.setup()
  renderApp(<App />, '/meetings/m1')
  await user.click(await screen.findByRole('button', { name: 'More actions' }))
  await user.click(screen.getByRole('menuitem', { name: 'Regenerate analysis' }))
  const dialog = screen.getByRole('alertdialog', { name: 'Regenerate the notes?' })
  expect(dialog).toHaveTextContent('items you confirmed or edited are kept')
  await user.click(within(dialog).getByRole('button', { name: 'Cancel' }))
  expect(api.regenerateMeeting).not.toHaveBeenCalled()

  await user.click(screen.getByRole('button', { name: 'More actions' }))
  await user.click(screen.getByRole('menuitem', { name: 'Regenerate analysis' }))
  await user.click(screen.getByRole('button', { name: 'Regenerate' }))
  expect(api.regenerateMeeting).toHaveBeenCalledWith('m1')
  expect(await screen.findByRole('list', { name: 'Processing steps' })).toBeInTheDocument()
})
