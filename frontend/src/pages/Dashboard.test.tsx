import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../App'
import { meetingFixture, transcriptFixture } from '../test/fixtures'
import { renderApp } from '../test/render'
import { fakeSession, setSession } from '../test/supabaseMock'

vi.mock('../lib/supabase', async () => {
  const { authMock } = await import('../test/supabaseMock')
  return { supabase: { auth: authMock } }
})

const api = vi.hoisted(() => ({
  getDashboard: vi.fn(),
  listMeetings: vi.fn(),
  listTemplates: vi.fn(),
  deleteMeeting: vi.fn(),
  getMeeting: vi.fn(),
  getTranscript: vi.fn(),
  exportMarkdown: vi.fn(),
  openSampleMeeting: vi.fn(),
}))
vi.mock('../lib/api', async (orig) => ({ ...(await orig<typeof import('../lib/api')>()), ...api }))

const summary = {
  id: 'm1', title: 'Capstone sprint planning', meeting_date: '2026-11-14', status: 'completed' as const,
  source_type: 'audio' as const, duration_seconds: 300, open_tasks: 3, created_at: '2026-11-14T10:00:00Z',
  template: 'sprint_planning',
}

beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  setSession(fakeSession)
  api.listTemplates.mockResolvedValue({ items: [] })
})

test('dashboard shows the three stat cards and recent meetings', async () => {
  api.getDashboard.mockResolvedValue({ meetings: 1, open_tasks: 3, overdue: 1, recent: [summary] })
  renderApp(<App />, '/')
  expect(await screen.findByText('Open tasks')).toBeInTheDocument()
  expect(screen.getByRole('link', { name: /Meetings\s*1/ })).toBeInTheDocument()
  expect(screen.getByRole('link', { name: /Overdue\s*1/ })).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'Capstone sprint planning' })).toHaveAttribute('href', '/meetings/m1')
  expect(screen.getByText('3 open tasks')).toBeInTheDocument()
})

test('empty dashboard invites the first upload', async () => {
  api.getDashboard.mockResolvedValue({ meetings: 0, open_tasks: 0, overdue: 0, recent: [] })
  renderApp(<App />, '/')
  expect(await screen.findByRole('link', { name: 'Upload your first meeting' })).toBeInTheDocument()
})

test('meetings list deletes after confirmation', async () => {
  api.listMeetings.mockResolvedValue({ items: [summary] })
  api.deleteMeeting.mockResolvedValue(undefined)
  const user = userEvent.setup()
  renderApp(<App />, '/meetings')
  await user.click(await screen.findByRole('button', { name: 'Delete Capstone sprint planning' }))
  const dialog = screen.getByRole('alertdialog')
  expect(within(dialog).getByText(/permanently deletes/)).toBeInTheDocument()
  await user.click(within(dialog).getByRole('button', { name: 'Delete meeting' }))
  await waitFor(() => expect(api.deleteMeeting).toHaveBeenCalledWith('m1'))
})

test('meeting page exports Markdown and includes printable notes with the disclaimer', async () => {
  api.getMeeting.mockResolvedValue(meetingFixture())
  api.getTranscript.mockResolvedValue(transcriptFixture)
  api.exportMarkdown.mockResolvedValue({ text: '# Notes', filename: 'n.md' })
  const user = userEvent.setup() // installs its own clipboard stub, so replace it afterwards
  const writeText = vi.fn().mockResolvedValue(undefined)
  Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true })
  renderApp(<App />, '/meetings/m1')
  await user.click(await screen.findByRole('button', { name: /Export/ }))
  await user.click(screen.getByRole('button', { name: /Copy Markdown/ }))
  await waitFor(() => expect(writeText).toHaveBeenCalledWith('# Notes'))
  expect(api.exportMarkdown).toHaveBeenCalledWith('m1', true)
  expect(document.querySelector('.print-area')).toHaveTextContent(
    'Please review the transcript, decisions, owners and deadlines',
  )
  expect(document.querySelector('.print-area')).toHaveTextContent('Update the project slides (unconfirmed)')
})

test('meetings search is debounced and sent to the API', async () => {
  api.listMeetings.mockResolvedValue({ items: [summary] })
  const user = userEvent.setup()
  renderApp(<App />, '/meetings')
  await user.type(await screen.findByLabelText('Search by title'), 'sprint')
  await waitFor(() =>
    expect(api.listMeetings).toHaveBeenLastCalledWith({
      q: 'sprint',
      from: undefined,
      to: undefined,
      template: undefined,
      content: undefined,
    }),
  )
  expect(api.listMeetings).not.toHaveBeenCalledWith(expect.objectContaining({ q: 's' }))
  expect(screen.getByRole('button', { name: 'Clear filters' })).toBeInTheDocument()
})

test('search inside meetings shows highlighted snippets (HIS-03)', async () => {
  api.listMeetings.mockResolvedValue({
    items: [{ ...summary, snippet: 'Firebase makes that \u27e6harder\u27e7 for us <b>x</b>' }],
  })
  const user = userEvent.setup()
  renderApp(<App />, '/meetings')
  await user.click(await screen.findByRole('checkbox', { name: /Search inside meetings/ }))
  await user.type(screen.getByLabelText('Search inside meetings'), 'harder')
  await waitFor(() =>
    expect(api.listMeetings).toHaveBeenLastCalledWith({
      q: 'harder',
      from: undefined,
      to: undefined,
      template: undefined,
      content: 'true',
    }),
  )
  const mark = await screen.findByText('harder', { selector: 'mark' })
  expect(mark.parentElement).toHaveTextContent('Firebase makes that harder for us <b>x</b>') // plain text
  expect(document.querySelector('b')).toBeNull()
})

test('first-run guide opens the sample meeting and can be hidden (ENG-04)', async () => {
  api.getDashboard.mockResolvedValue({ meetings: 0, open_tasks: 0, overdue: 0, recent: [] })
  api.openSampleMeeting.mockResolvedValue({ id: 'sample1' })
  api.getMeeting.mockResolvedValue(meetingFixture({ id: 'sample1', is_sample: true }))
  api.getTranscript.mockResolvedValue(transcriptFixture)
  const user = userEvent.setup()
  renderApp(<App />, '/')
  expect(await screen.findByRole('heading', { name: 'Get started with MeetWise' })).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Open the sample meeting' }))
  expect(api.openSampleMeeting).toHaveBeenCalled()
  expect(await screen.findByText(/This is a sample meeting from a made-up script/)).toBeInTheDocument()
})

test('the guide stays hidden once hidden, and is not shown once the user has a meeting', async () => {
  api.getDashboard.mockResolvedValue({ meetings: 1, open_tasks: 0, overdue: 0, recent: [{ ...summary, is_sample: true }] })
  const user = userEvent.setup()
  const { unmount } = renderApp(<App />, '/')
  await user.click(await screen.findByRole('button', { name: 'Hide this guide' }))
  expect(screen.queryByRole('heading', { name: 'Get started with MeetWise' })).not.toBeInTheDocument()
  expect(localStorage.getItem('meetwise.guideHidden')).toBe('1')
  unmount()

  localStorage.clear()
  api.getDashboard.mockResolvedValue({ meetings: 1, open_tasks: 3, overdue: 0, recent: [summary] })
  renderApp(<App />, '/')
  await screen.findByText('Open tasks')
  expect(screen.queryByRole('heading', { name: 'Get started with MeetWise' })).not.toBeInTheDocument()
})
