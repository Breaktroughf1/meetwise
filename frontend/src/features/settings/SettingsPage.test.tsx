import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../../App'
import { renderApp } from '../../test/render'
import { authMock, fakeSession, setSession } from '../../test/supabaseMock'

vi.mock('../../lib/supabase', async () => {
  const { authMock } = await import('../../test/supabaseMock')
  return { supabase: { auth: authMock } }
})
const api = vi.hoisted(() => ({ getMe: vi.fn(), updateMe: vi.fn(), deleteMe: vi.fn() }))
vi.mock('../../lib/api', async (orig) => ({ ...(await orig<typeof import('../../lib/api')>()), ...api }))

const profile = { id: 'u1', email: 'priya@example.test', display_name: null, created_at: '2026-11-10T00:00:00Z', meetings: 3 }

beforeEach(() => {
  vi.clearAllMocks()
  sessionStorage.clear()
  setSession(fakeSession)
  api.getMe.mockResolvedValue(profile)
})

test('shows the profile and saves a display name', async () => {
  api.updateMe.mockResolvedValue({ ...profile, display_name: 'Priya' })
  const user = userEvent.setup()
  renderApp(<App />, '/settings')
  await screen.findByRole('heading', { name: 'Profile' })
  expect(screen.getByText('3')).toBeInTheDocument()
  await user.type(screen.getByLabelText('Display name'), 'Priya')
  await user.click(screen.getByRole('button', { name: 'Save' }))
  expect(api.updateMe).toHaveBeenCalledWith('Priya')
  expect(await screen.findByText('Saved')).toBeInTheDocument()
})

test('account deletion requires typing DELETE, then signs out', async () => {
  api.deleteMe.mockResolvedValue(undefined)
  authMock.signOut.mockResolvedValue({ error: null })
  const user = userEvent.setup()
  renderApp(<App />, '/settings')
  const button = await screen.findByRole('button', { name: 'Delete my account' })
  await user.type(screen.getByLabelText('Type DELETE to confirm'), 'delete')
  expect(button).toBeDisabled()
  await user.clear(screen.getByLabelText('Type DELETE to confirm'))
  await user.type(screen.getByLabelText('Type DELETE to confirm'), 'DELETE')
  await user.click(button)
  await waitFor(() => expect(api.deleteMe).toHaveBeenCalled())
  await waitFor(() => expect(authMock.signOut).toHaveBeenCalledWith({ scope: 'local' }))
  expect(sessionStorage.getItem('meetwise.accountDeleted')).toBe('1')
})
