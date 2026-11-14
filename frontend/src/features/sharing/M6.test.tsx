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
  askMeetings: vi.fn(),
  semanticSearch: vi.fn(),
  getSharedNotes: vi.fn(),
  getMeeting: vi.fn(),
  getMeetingStatus: vi.fn(),
  getTranscript: vi.fn(),
  listShareLinks: vi.fn(),
  createShareLink: vi.fn(),
  getFeedback: vi.fn(),
  sendFeedback: vi.fn(),
  listWorkspaces: vi.fn(),
}))
vi.mock('../../lib/api', async (orig) => ({ ...(await orig<typeof import('../../lib/api')>()), ...api }))

const hit = {
  meeting_id: 'm1', title: 'Capstone sprint planning', meeting_date: '2026-11-14', segment_idx: 1,
  start_ms: 48000, speaker: 'Priya', text: 'Final answer: Supabase.', score: 0.9,
}

beforeEach(() => {
  vi.clearAllMocks()
  setSession(fakeSession)
  api.getMeeting.mockResolvedValue(meetingFixture())
  api.getTranscript.mockResolvedValue(transcriptFixture)
  api.listShareLinks.mockResolvedValue([])
  api.getFeedback.mockResolvedValue(null)
  api.listWorkspaces.mockResolvedValue([])
})

test('Ask shows an answer with its sources, or says it found nothing (SRCH-02)', async () => {
  api.askMeetings.mockResolvedValueOnce({ found: true, answer: 'Supabase.', citations: [hit], prompt_version: 'qa-v1.0' })
  const user = userEvent.setup()
  renderApp(<App />, '/ask')
  await user.type(await screen.findByLabelText('Question'), 'Which database did we choose?')
  await user.click(screen.getByRole('button', { name: 'Ask' }))
  expect(await screen.findByText('Supabase.')).toBeInTheDocument()
  const sources = screen.getByRole('list', { name: 'Sources' })
  expect(within(sources).getByRole('link', { name: 'Capstone sprint planning' })).toHaveAttribute('href', '/meetings/m1')

  api.askMeetings.mockResolvedValueOnce({ found: false, answer: '', citations: [], prompt_version: 'qa-v1.0' })
  await user.click(screen.getByRole('button', { name: 'Ask' }))
  expect(await screen.findByText("I couldn't find this in your meetings.")).toBeInTheDocument()
})

test('Find moments by meaning lists matching segments (SRCH-01)', async () => {
  api.semanticSearch.mockResolvedValue({ items: [hit] })
  const user = userEvent.setup()
  renderApp(<App />, '/ask')
  await user.type(await screen.findByLabelText('Describe what was said'), 'database choice')
  await user.click(screen.getByRole('button', { name: 'Find' }))
  expect(await screen.findByRole('list', { name: 'Matching moments' })).toHaveTextContent('Final answer: Supabase.')
})

test('shared notes are public, read-only and show the disclaimer (EXP-04)', async () => {
  setSession(null)
  api.getSharedNotes.mockResolvedValue({
    title: 'Capstone sprint planning', meeting_date: '2026-11-14', duration_seconds: 300, overview: 'We chose Supabase.',
    key_points: [{ topic: 'Stack', points: ['FastAPI'] }], decisions: [{ decision_text: 'Use Supabase', confirmed: false }],
    action_items: [{ task_text: 'Write the API spec', owner: 'Ravi', due_date: null, due_date_text: 'by Friday', status: 'pending', confirmed: true }],
    open_questions: [], expires_at: '2026-11-21T00:00:00Z',
  })
  renderApp(<App />, '/s/tok123')
  expect(await screen.findByRole('heading', { name: 'Capstone sprint planning' })).toBeInTheDocument()
  expect(screen.getByRole('note')).toHaveTextContent('AI output may contain omissions or errors')
  expect(screen.getByText(/Use Supabase/)).toHaveTextContent('(unconfirmed)')
  expect(api.getSharedNotes).toHaveBeenCalledWith('tok123')
})

test('an expired share link says so', async () => {
  setSession(null)
  api.getSharedNotes.mockRejectedValue(new ApiError(404, 'E-GEN-02', "We couldn't find that."))
  renderApp(<App />, '/s/expired')
  expect(await screen.findByText(/This link has expired or was turned off/)).toBeInTheDocument()
})

test('owner creates a share link and rates the notes (EXP-04, ENG-02)', async () => {
  api.createShareLink.mockResolvedValue({ id: 'l1', token: 'tok', expires_at: '2026-11-21T00:00:00Z', created_at: '' })
  api.sendFeedback.mockResolvedValue({ rating: 'down', comment: 'Missed a task' })
  const user = userEvent.setup()
  renderApp(<App />, '/meetings/m1')
  await user.click(await screen.findByRole('button', { name: /Share/ }))
  const dialog = screen.getByRole('dialog', { name: 'Share read-only notes' })
  await user.selectOptions(within(dialog).getByLabelText('Link expires after'), '30')
  await user.click(within(dialog).getByRole('button', { name: 'Create link' }))
  expect(api.createShareLink).toHaveBeenCalledWith('m1', 30)
  expect(await within(dialog).findByLabelText('Share link')).toHaveValue(`${window.location.origin}/s/tok`)
  await user.keyboard('{Escape}')

  await user.click(screen.getByRole('button', { name: /Not useful/ }))
  await user.type(screen.getByLabelText(/Anything we should improve/), 'Missed a task')
  await user.click(screen.getByRole('button', { name: 'Send feedback' }))
  expect(api.sendFeedback).toHaveBeenCalledWith('m1', { rating: 'down', comment: 'Missed a task' })
  expect(await screen.findByText('Thanks for the feedback')).toBeInTheDocument()
})
