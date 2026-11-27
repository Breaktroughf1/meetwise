import { screen, waitFor, within } from '@testing-library/react'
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
  listWorkspaces: vi.fn(),
  createWorkspace: vi.fn(),
  getWorkspace: vi.fn(),
  createInvite: vi.fn(),
  acceptInvite: vi.fn(),
  getMeeting: vi.fn(),
  getMeetingStatus: vi.fn(),
  getTranscript: vi.fn(),
  updateMeeting: vi.fn(),
}))
vi.mock('../../lib/api', async (orig) => ({ ...(await orig<typeof import('../../lib/api')>()), ...api }))

const ws = { id: 'w1', name: 'Capstone team', role: 'admin' as const, members: 1 }
const detail = {
  id: 'w1', name: 'Capstone team', role: 'admin' as const, invites: [],
  members: [{ user_id: 'u1', role: 'admin' as const, label: 'Priya', is_you: true }],
}

beforeEach(() => {
  vi.clearAllMocks()
  setSession(fakeSession)
  api.listWorkspaces.mockResolvedValue([ws])
  api.getWorkspace.mockResolvedValue(detail)
  api.getTranscript.mockResolvedValue(transcriptFixture)
})

test('create a workspace (TEAM-01)', async () => {
  api.listWorkspaces.mockResolvedValue([])
  api.createWorkspace.mockResolvedValue(ws)
  const user = userEvent.setup()
  renderApp(<App />, '/workspaces')
  expect(await screen.findByText('You are not in any workspace yet.')).toBeInTheDocument()
  await user.type(screen.getByLabelText('New workspace name'), 'Capstone team')
  await user.click(screen.getByRole('button', { name: 'Create workspace' }))
  expect(api.createWorkspace).toHaveBeenCalledWith('Capstone team')
  expect(await screen.findByRole('heading', { name: 'Capstone team' })).toBeInTheDocument()
})

test('admin creates an invitation link to copy', async () => {
  api.createInvite.mockResolvedValue({ id: 'i1', email: 'ravi@example.test', expires_at: '2026-11-21T00:00:00Z', token: 'tok123' })
  const user = userEvent.setup()
  renderApp(<App />, '/workspaces/w1')
  await user.type(await screen.findByLabelText('Email address'), 'ravi@example.test')
  await user.click(screen.getByRole('button', { name: 'Create invitation link' }))
  expect(api.createInvite).toHaveBeenCalledWith('w1', 'ravi@example.test')
  expect(await screen.findByLabelText('Invitation link')).toHaveValue(`${window.location.origin}/invite/tok123`)
})

test('an unusable invitation shows one message for every reason', async () => {
  api.acceptInvite.mockRejectedValue(new ApiError(404, 'E-GEN-02', "We couldn't find that."))
  const user = userEvent.setup()
  renderApp(<App />, '/invite/sometoken')
  await user.click(await screen.findByRole('button', { name: 'Join workspace' }))
  expect(await screen.findByRole('alert')).toHaveTextContent("This invitation can't be used.")
})

test('a member sees a workspace meeting read-only (TEAM-02)', async () => {
  api.getMeeting.mockResolvedValue(
    meetingFixture({ workspace_id: 'w1', workspace_name: 'Capstone team', is_owner: false, can_delete: false }),
  )
  renderApp(<App />, '/meetings/m1')
  await screen.findByRole('heading', { name: 'Action items' })
  expect(screen.getByText(/Capstone team/)).toHaveTextContent('read only')
  for (const name of ['More actions', /Add task/, 'Edit overview', 'Delete']) {
    expect(screen.queryByRole('button', { name })).not.toBeInTheDocument()
  }
  expect(screen.getByRole('button', { name: /Export/ })).toBeInTheDocument()
})

test('owner moves a personal meeting into a workspace (TEAM-03)', async () => {
  api.getMeeting.mockResolvedValue(meetingFixture())
  api.updateMeeting.mockResolvedValue(meetingFixture({ workspace_id: 'w1', workspace_name: 'Capstone team' }))
  const user = userEvent.setup()
  renderApp(<App />, '/meetings/m1')
  await user.click(await screen.findByRole('button', { name: 'More actions' }))
  await user.click(screen.getByRole('menuitem', { name: 'Move to workspace' }))
  const dialog = screen.getByRole('dialog', { name: 'Move to a workspace?' })
  expect(dialog).toHaveTextContent("can't be moved back to Personal")
  await user.click(within(dialog).getByRole('button', { name: 'Move meeting' }))
  expect(api.updateMeeting).toHaveBeenCalledWith('m1', { workspace_id: 'w1' })
  await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Move to a workspace?' })).not.toBeInTheDocument())
  await user.click(screen.getByRole('button', { name: 'More actions' }))
  expect(screen.queryByRole('menuitem', { name: 'Move to workspace' })).not.toBeInTheDocument()
})
