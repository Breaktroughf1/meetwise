import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../../App'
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
  editTranscript: vi.fn(),
  updateMeeting: vi.fn(),
}))
vi.mock('../../lib/api', async (orig) => ({
  ...(await orig<typeof import('../../lib/api')>()),
  ...api,
}))

beforeEach(() => {
  vi.clearAllMocks()
  setSession(fakeSession)
  api.getMeeting.mockResolvedValue(meetingFixture())
  api.getTranscript.mockResolvedValue(transcriptFixture)
})

test('edit the transcript and toggle the original (REV-05, TC-25)', async () => {
  const edited = {
    segments: transcriptFixture.segments.map((s) =>
      s.idx === 1 ? { ...s, text: 'Final answer: Supabase, confirmed.', edited: true } : s,
    ),
  }
  api.editTranscript.mockResolvedValue(edited)
  const user = userEvent.setup()
  renderApp(<App />, '/meetings/m1')
  await user.click(await screen.findByRole('tab', { name: 'Transcript' }))
  await user.click(await screen.findByRole('button', { name: /Edit transcript/ }))

  const box = screen.getByRole('textbox', { name: 'Priya at 00:48' })
  await user.clear(box)
  expect(screen.getByRole('button', { name: 'Save changes' })).toBeDisabled() // never empty
  await user.type(box, 'Final answer: Supabase, confirmed.')
  await user.click(screen.getByRole('button', { name: 'Save changes' }))
  // Only the changed segment is sent.
  expect(api.editTranscript).toHaveBeenCalledWith('m1', [{ idx: 1, text: 'Final answer: Supabase, confirmed.' }])

  const list = await screen.findByRole('list', { name: 'Transcript' })
  expect(within(list).getByText('Final answer: Supabase, confirmed.')).toBeInTheDocument()
  expect(within(list).getByText('Edited')).toBeInTheDocument()
  await user.click(screen.getByRole('checkbox', { name: 'View original' }))
  expect(within(list).getByText('Final answer: Supabase.')).toBeInTheDocument()
  expect(within(list).queryByText('Edited')).not.toBeInTheDocument()
})

test('View original is hidden until something was edited', async () => {
  const user = userEvent.setup()
  renderApp(<App />, '/meetings/m1')
  await user.click(await screen.findByRole('tab', { name: 'Transcript' }))
  await screen.findByRole('list', { name: 'Transcript' })
  expect(screen.queryByRole('checkbox', { name: 'View original' })).not.toBeInTheDocument()
})

test('rename speakers (STT-04)', async () => {
  api.updateMeeting.mockResolvedValue(meetingFixture({ speaker_names: { Ravi: 'Ravi Kumar' } }))
  const user = userEvent.setup()
  renderApp(<App />, '/meetings/m1')
  await user.click(await screen.findByRole('tab', { name: 'Transcript' }))
  await user.click(await screen.findByRole('button', { name: 'Rename speakers' }))
  const form = screen.getByRole('form', { name: 'Rename speakers' })
  expect(within(form).getByRole('textbox', { name: 'Name for Priya' })).toHaveValue('')
  await user.type(within(form).getByRole('textbox', { name: 'Name for Ravi' }), 'Ravi Kumar')
  await user.click(within(form).getByRole('button', { name: 'Save names' }))
  expect(api.updateMeeting).toHaveBeenCalledWith('m1', { speaker_names: { Priya: '', Ravi: 'Ravi Kumar' } })
  expect(screen.queryByRole('form', { name: 'Rename speakers' })).not.toBeInTheDocument()
})
