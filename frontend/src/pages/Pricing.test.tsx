import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../App'
import { renderApp } from '../test/render'
import { fakeSession, setSession } from '../test/supabaseMock'

vi.mock('../lib/supabase', async () => {
  const { authMock } = await import('../test/supabaseMock')
  return { supabase: { auth: authMock } }
})
const api = vi.hoisted(() => ({ getWaitlist: vi.fn(), joinWaitlist: vi.fn(), leaveWaitlist: vi.fn() }))
vi.mock('../lib/api', async (orig) => ({ ...(await orig<typeof import('../lib/api')>()), ...api }))

beforeEach(() => {
  vi.clearAllMocks()
})

test('signed out: plans from the MRD and a link to create an account (ENG-05)', async () => {
  setSession(null)
  renderApp(<App />, '/pricing')
  expect(await screen.findByRole('heading', { name: 'Plans and pricing' })).toBeInTheDocument()
  for (const name of ['Free', 'Student', 'Pro', 'Team']) expect(screen.getByRole('heading', { name })).toBeInTheDocument()
  expect(screen.getByText('₹149/month')).toBeInTheDocument()
  expect(screen.getByText(/Nothing is charged and no payment details are asked for/)).toBeInTheDocument()
  expect(screen.getAllByRole('link', { name: 'Create an account to join the waitlist' })).toHaveLength(3)
  expect(api.getWaitlist).not.toHaveBeenCalled()
})

test('signed in: join, switch and leave the waitlist', async () => {
  setSession(fakeSession)
  api.getWaitlist.mockResolvedValue(null)
  api.joinWaitlist.mockResolvedValue({ plan: 'student', billing: 'yearly', note: null, created_at: '2026-11-15T00:00:00Z' })
  api.leaveWaitlist.mockResolvedValue(undefined)
  const user = userEvent.setup()
  renderApp(<App />, '/pricing')
  await user.click(await screen.findByRole('button', { name: 'Join the Student waitlist (yearly)' }))
  expect(api.joinWaitlist).toHaveBeenCalledWith('student', 'yearly')
  expect(await screen.findByText(/You're on the waitlist for Student \(yearly\)/)).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Join the Pro waitlist' })).toBeEnabled()
  await user.click(screen.getByRole('button', { name: 'Leave the waitlist' }))
  expect(api.leaveWaitlist).toHaveBeenCalled()
  expect(await screen.findByRole('button', { name: 'Join the Student waitlist (monthly)' })).toBeInTheDocument()
  expect(screen.queryByText(/You're on the waitlist/)).not.toBeInTheDocument()
})
