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

beforeEach(() => {
  vi.clearAllMocks()
  sessionStorage.clear()
  setSession(null)
})

test('sign-in links to reset; reset shows the neutral message (AUTH-03)', async () => {
  authMock.resetPasswordForEmail.mockResolvedValue({ data: {}, error: null })
  const user = userEvent.setup()
  renderApp(<App />, '/login')
  await user.click(await screen.findByRole('link', { name: 'Forgot password?' }))
  await user.type(await screen.findByLabelText('Email'), 'nobody@example.test')
  await user.click(screen.getByRole('button', { name: 'Send reset link' }))
  expect(authMock.resetPasswordForEmail).toHaveBeenCalledWith('nobody@example.test', {
    redirectTo: `${window.location.origin}/reset/update`,
  })
  expect(await screen.findByText(/If an account exists for that email/)).toBeInTheDocument()
})

test('an invalid or expired link explains and offers a new one', async () => {
  renderApp(<App />, '/reset/update')
  expect(await screen.findByText(/invalid or has expired/)).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'Request a new link' })).toHaveAttribute('href', '/reset')
})

test('recovery session can set a new password, then every session is signed out', async () => {
  setSession(fakeSession)
  authMock.updateUser.mockResolvedValue({ data: {}, error: null })
  authMock.signOut.mockResolvedValue({ error: null })
  const user = userEvent.setup()
  renderApp(<App />, '/reset/update')
  await user.type(await screen.findByLabelText('New password'), 'a-new-long-password')
  await user.type(screen.getByLabelText('Confirm new password'), 'a-new-long-password')
  await user.click(screen.getByRole('button', { name: 'Change password' }))
  await waitFor(() => expect(authMock.updateUser).toHaveBeenCalledWith({ password: 'a-new-long-password' }))
  expect(authMock.signOut).toHaveBeenCalledWith({ scope: 'global' })
  expect(sessionStorage.getItem('meetwise.passwordChanged')).toBe('1')
})

test('a used or expired link is refused even when already signed in', async () => {
  setSession(fakeSession)
  window.history.replaceState(null, '', '/reset/update#error=access_denied&error_code=otp_expired')
  renderApp(<App />, '/reset/update')
  expect(await screen.findByText(/invalid or has expired/)).toBeInTheDocument()
  expect(screen.queryByLabelText('New password')).not.toBeInTheDocument()
  window.history.replaceState(null, '', '/')
})
