import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, test, vi } from 'vitest'
import App from '../App'
import { expectNoAxeViolations } from '../test/axe'
import { meetingFixture, transcriptFixture } from '../test/fixtures'
import { renderApp } from '../test/render'
import { authMock, fakeSession, setSession } from '../test/supabaseMock'

// M3 accessibility pass: automated axe checks of the main screens (keyboard and screen-reader
// basics: names, roles, labels, landmarks, ARIA). Runs in CI with the frontend tests.
vi.mock('../lib/supabase', async () => {
  const { authMock } = await import('../test/supabaseMock')
  return { supabase: { auth: authMock } }
})

const summary = {
  id: 'm1', title: 'Capstone sprint planning', meeting_date: '2026-11-14', status: 'completed' as const,
  source_type: 'audio' as const, duration_seconds: 300, open_tasks: 2, created_at: '2026-11-14T10:00:00Z',
}
const api = vi.hoisted(() => ({
  getHealth: vi.fn(),
  getDashboard: vi.fn(),
  listMeetings: vi.fn(),
  getMeeting: vi.fn(),
  getMeetingStatus: vi.fn(),
  getTranscript: vi.fn(),
  listTasks: vi.fn(),
  getMe: vi.fn(),
  listWorkspaces: vi.fn(),
  getWorkspace: vi.fn(),
  getWaitlist: vi.fn(),
  getMetrics: vi.fn(),
}))
vi.mock('../lib/api', async (orig) => ({ ...(await orig<typeof import('../lib/api')>()), ...api }))

beforeEach(() => {
  vi.clearAllMocks()
  setSession(fakeSession)
  api.getHealth.mockResolvedValue({ status: 'ok', version: 'test', providers: { stt: 'fake', llm: 'fake' }, gemini_tier: 'paid' })
  api.getDashboard.mockResolvedValue({ meetings: 1, open_tasks: 2, overdue: 0, recent: [summary] })
  api.listMeetings.mockResolvedValue({ items: [{ ...summary, snippet: 'a ⟦match⟧ here' }] })
  api.getMeeting.mockResolvedValue(meetingFixture())
  api.getTranscript.mockResolvedValue(transcriptFixture)
  api.listTasks.mockResolvedValue({ items: [] })
  api.getMe.mockResolvedValue({
    id: 'u1', email: 'p@example.test', display_name: null, created_at: '2026-11-10T00:00:00Z', meetings: 1,
    audio_retention_days: 30,
    reminders_enabled: true,
  })
  authMock.mfa.listFactors.mockResolvedValue({ data: { all: [] }, error: null })
  api.listWorkspaces.mockResolvedValue([{ id: 'w1', name: 'Team', role: 'admin', members: 2 }])
  api.getWorkspace.mockResolvedValue({
    id: 'w1', name: 'Team', role: 'admin',
    members: [
      { user_id: 'u1', role: 'admin', label: 'Priya', is_you: true },
      { user_id: 'u2', role: 'member', label: 'ravi@example.test', is_you: false },
    ],
    invites: [{ id: 'i1', email: 'anita@example.test', expires_at: '2026-11-21T00:00:00Z' }],
  })
})

test('workspaces list', async () => {
  renderApp(<App />, '/workspaces')
  await screen.findByRole('link', { name: 'Team' })
  await expectNoAxeViolations()
})

test('workspace page with members and invitations', async () => {
  renderApp(<App />, '/workspaces/w1')
  await screen.findByRole('heading', { name: 'Invite people' })
  await expectNoAxeViolations()
})

test('dashboard', async () => {
  renderApp(<App />, '/')
  await screen.findByText('Capstone sprint planning')
  await expectNoAxeViolations()
})

test('dashboard with the first-run guide (ENG-04)', async () => {
  api.getDashboard.mockResolvedValue({ meetings: 0, open_tasks: 0, overdue: 0, recent: [] })
  renderApp(<App />, '/')
  await screen.findByRole('heading', { name: 'Get started with MeetWise' })
  await expectNoAxeViolations()
})

test('pricing page (ENG-05)', async () => {
  api.getWaitlist.mockResolvedValue({ plan: 'pro', billing: 'monthly', note: null, created_at: '2026-11-15T00:00:00Z' })
  renderApp(<App />, '/pricing')
  await screen.findByText(/You're on the waitlist for Pro/)
  await expectNoAxeViolations()
})

test('metrics dashboard (M8)', async () => {
  api.getMetrics.mockResolvedValue({
    days: 30, totals: { meeting_created: 2 }, active_users: 2,
    weekly: [{ week: '2026-11-09', active_users: 2, signed_up: 1, meeting_created: 2, processing_completed: 2, processing_failed: 0, notes_viewed: 3, export: 1 }],
    processing: { completed: 2, failed: 0, success_rate: 1, failures_by_code: {} },
    activation: { signed_up: 1, created_a_meeting: 1 }, meetings_by_source: { audio: 2 }, meetings_by_duration: {},
    exports_by_format: {}, feedback: {}, item_edits_by_field: {}, trust: { confirmed: 1, edited: 0, deleted: 0 }, waitlist: {},
  })
  renderApp(<App />, '/admin/metrics')
  await screen.findByRole('heading', { name: 'By week' })
  await expectNoAxeViolations()
})

test('meetings list with search inside meetings', async () => {
  renderApp(<App />, '/meetings?content=true&q=match')
  await screen.findByText('match', { selector: 'mark' })
  await expectNoAxeViolations()
})

test('meeting notes, editing, transcript and export dialog', async () => {
  const user = userEvent.setup()
  renderApp(<App />, '/meetings/m1')
  await screen.findByRole('heading', { name: 'Action items' })
  await expectNoAxeViolations()
  await user.click(screen.getByRole('button', { name: 'Edit key points' }))
  await expectNoAxeViolations()
  await user.click(screen.getByRole('button', { name: 'Done' }))
  await user.click(screen.getByRole('tab', { name: 'Transcript' }))
  await screen.findByRole('list', { name: 'Transcript' })
  await user.click(screen.getByRole('button', { name: 'Rename speakers' }))
  await expectNoAxeViolations()
  await user.click(screen.getByRole('button', { name: /Edit transcript/ }))
  await expectNoAxeViolations()
  await user.click(screen.getByRole('button', { name: 'Cancel' }))
  await user.click(screen.getByRole('button', { name: /Export/ }))
  await screen.findByRole('dialog', { name: 'Export notes' })
  await expectNoAxeViolations()
})

test('new meeting', async () => {
  renderApp(<App />, '/meetings/new')
  await screen.findByRole('heading', { name: /New meeting/ })
  await expectNoAxeViolations()
})

test('my tasks and settings', async () => {
  renderApp(<App />, '/tasks')
  await screen.findByRole('heading', { name: /My tasks/i })
  await expectNoAxeViolations()
})

test('settings', async () => {
  renderApp(<App />, '/settings')
  await screen.findByRole('heading', { name: 'Audio retention' })
  await expectNoAxeViolations()
})

test('sign in and register', async () => {
  setSession(null)
  renderApp(<App />, '/login')
  await screen.findByRole('button', { name: /Sign in/ })
  await expectNoAxeViolations()
})

test('the axe check itself catches violations', async () => {
  const div = document.createElement('div')
  div.innerHTML = '<img src="x.png"><button></button><input type="text">'
  document.body.appendChild(div)
  const axe = (await import('axe-core')).default
  const result = await axe.run(div, { rules: { 'color-contrast': { enabled: false } } })
  const ids = result.violations.map((v) => v.id)
  div.remove()
  for (const id of ['image-alt', 'button-name', 'label']) if (!ids.includes(id)) throw new Error(`axe missed ${id}`)
})

test('ask page', async () => {
  renderApp(<App />, '/ask')
  await screen.findByRole('heading', { name: 'Ask your meetings' })
  await expectNoAxeViolations()
})
