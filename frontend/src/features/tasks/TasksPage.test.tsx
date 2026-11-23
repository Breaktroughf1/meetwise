import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../../App'
import { meetingFixture } from '../../test/fixtures'
import { renderApp } from '../../test/render'
import { fakeSession, setSession } from '../../test/supabaseMock'

vi.mock('../../lib/supabase', async () => {
  const { authMock } = await import('../../test/supabaseMock')
  return { supabase: { auth: authMock } }
})
const api = vi.hoisted(() => ({ listTasks: vi.fn(), updateActionItem: vi.fn(), getDashboard: vi.fn(), getMe: vi.fn() }))
vi.mock('../../lib/api', async (orig) => ({ ...(await orig<typeof import('../../lib/api')>()), ...api }))

const task = { ...meetingFixture().action_items[0]!, meeting_id: 'm1', meeting_title: 'Capstone sprint planning', meeting_date: '2026-11-14' }

beforeEach(() => {
  vi.clearAllMocks()
  setSession(fakeSession)
  api.listTasks.mockResolvedValue({ items: [task] })
})

test('lists tasks across meetings with links and filters', async () => {
  const user = userEvent.setup()
  renderApp(<App />, '/tasks?due=overdue')
  expect(await screen.findByRole('link', { name: 'Capstone sprint planning' })).toHaveAttribute('href', '/meetings/m1')
  expect(api.listTasks).toHaveBeenCalledWith({ status: 'open', due: 'overdue', owner: undefined, assigned: undefined })
  await user.selectOptions(screen.getByLabelText('Status'), 'completed')
  await waitFor(() => expect(api.listTasks).toHaveBeenLastCalledWith({ status: 'completed', due: 'overdue', owner: undefined, assigned: undefined }))
  await user.type(screen.getByLabelText('Owner'), 'ravi')
  await waitFor(() => expect(api.listTasks).toHaveBeenLastCalledWith(expect.objectContaining({ owner: 'ravi' })))
})

test('changes a task status inline', async () => {
  api.updateActionItem.mockResolvedValue({})
  const user = userEvent.setup()
  renderApp(<App />, '/tasks')
  await user.selectOptions(await screen.findByLabelText('Status of Write the API spec'), 'in_progress')
  expect(api.updateActionItem).toHaveBeenCalledWith('m1', 'a1', { status: 'in_progress' })
})

test('dashboard cards link to filtered lists', async () => {
  api.getDashboard.mockResolvedValue({ meetings: 1, open_tasks: 3, overdue: 1, recent: [] })
  renderApp(<App />, '/')
  expect(await screen.findByRole('link', { name: /Overdue\s*1/ })).toHaveAttribute('href', '/tasks?due=overdue')
  expect(screen.getByRole('link', { name: /Open tasks\s*3/ })).toHaveAttribute('href', '/tasks')
})

test('Assigned to me asks the API for my tasks and labels why each one is mine (S-08)', async () => {
  api.getMe.mockResolvedValue({ display_name: 'Ravi Kumar' })
  api.listTasks.mockResolvedValue({
    items: [
      { ...task, assignment: 'name' },
      { ...task, id: 'a2', task_text: 'Linked one', assignment: 'linked' },
    ],
  })
  const user = userEvent.setup()
  renderApp(<App />, '/tasks')
  expect(await screen.findByRole('heading', { name: 'Tasks' })).toBeInTheDocument()
  await user.click(screen.getByRole('radio', { name: 'Assigned to me' }))
  await waitFor(() => expect(api.listTasks).toHaveBeenLastCalledWith(expect.objectContaining({ assigned: 'true' })))
  expect(await screen.findByText('Matches your name')).toBeInTheDocument()
  expect(screen.getByText('Linked to you')).toBeInTheDocument()
  expect(screen.queryByText(/Only tasks linked to you are shown/)).not.toBeInTheDocument()
})

test('Assigned to me without a display name points to Settings', async () => {
  api.getMe.mockResolvedValue({ display_name: null })
  api.listTasks.mockResolvedValue({ items: [] })
  renderApp(<App />, '/tasks?show=mine')
  expect(await screen.findByText(/Only tasks linked to you are shown/)).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'Add your name in Settings' })).toHaveAttribute('href', '/settings')
  expect(await screen.findByText('No tasks are assigned to you.')).toBeInTheDocument()
})
