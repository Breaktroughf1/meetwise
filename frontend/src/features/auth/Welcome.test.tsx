import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../../App'
import { renderApp } from '../../test/render'
import { fakeSession, setSession } from '../../test/supabaseMock'

vi.mock('../../lib/supabase', async () => {
  const { authMock } = await import('../../test/supabaseMock')
  return { supabase: { auth: authMock } }
})
const api = vi.hoisted(() => ({ completeOnboarding: vi.fn(), updateMe: vi.fn(), getDashboard: vi.fn(), getHealth: vi.fn() }))
vi.mock('../../lib/api', async (orig) => ({ ...(await orig<typeof import('../../lib/api')>()), ...api }))

beforeEach(() => {
  vi.clearAllMocks()
  setSession(fakeSession)
  api.getDashboard.mockResolvedValue({ meetings: 0, open_tasks: 0, overdue: 0, recent: [] })
  api.getHealth.mockResolvedValue({ status: 'ok', version: 't', providers: { stt: 'fake', llm: 'fake' }, gemini_tier: 'paid' })
})

test('Welcome step after Google sign-in creates the profile (AUTH-06)', async () => {
  api.completeOnboarding.mockResolvedValue(undefined)
  api.updateMe.mockResolvedValue({})
  const user = userEvent.setup()
  renderApp(<App />, '/welcome')
  expect(await screen.findByText(/finish setting up your account/)).toBeInTheDocument()
  const button = screen.getByRole('button', { name: 'Continue' })
  expect(button).toBeDisabled()
  await user.click(screen.getByRole('checkbox', { name: 'I am 18 or older' }))
  await user.click(screen.getByRole('checkbox', { name: /Privacy Notice/ }))
  expect(button).toBeDisabled() // a name is needed too (S-01)
  await user.type(screen.getByLabelText('Your name'), ' Priya  Sharma ')
  await user.click(button)
  expect(api.completeOnboarding).toHaveBeenCalledWith('v0.3')
  expect(api.updateMe).toHaveBeenCalledWith('Priya Sharma')
  expect(await screen.findByRole('heading', { name: 'Dashboard' })).toBeInTheDocument()
})

test('Google button is hidden unless enabled', async () => {
  setSession(null)
  renderApp(<App />, '/login')
  await screen.findByRole('button', { name: /Sign in/ })
  expect(screen.queryByRole('button', { name: /Continue with Google/ })).not.toBeInTheDocument()
})
