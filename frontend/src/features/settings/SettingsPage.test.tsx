import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../../App'
import { renderApp } from '../../test/render'
import { authMock, fakeSession, setSession } from '../../test/supabaseMock'

vi.mock('../../lib/supabase', async () => {
  const { authMock } = await import('../../test/supabaseMock')
  return { supabase: { auth: authMock } }
})
const api = vi.hoisted(() => ({ getMe: vi.fn(), updateMe: vi.fn(), deleteMe: vi.fn(), updateRetention: vi.fn(), updateReminders: vi.fn(), downloadMyData: vi.fn() }))
vi.mock('../../lib/api', async (orig) => ({ ...(await orig<typeof import('../../lib/api')>()), ...api }))

const profile = { id: 'u1', email: 'priya@example.test', display_name: null, created_at: '2026-11-10T00:00:00Z', meetings: 3, audio_retention_days: 30 as const, reminders_enabled: true }

beforeEach(() => {
  vi.clearAllMocks()
  sessionStorage.clear()
  setSession(fakeSession)
  api.getMe.mockResolvedValue(profile)
  authMock.mfa.listFactors.mockResolvedValue({ data: { all: [] }, error: null })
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

test('two-step verification: set up with a QR code and a 6-digit code (RR-5)', async () => {
  authMock.mfa.enroll.mockResolvedValue({
    data: { id: 'f1', totp: { qr_code: 'data:image/svg+xml;utf-8,<svg/>', secret: 'ABCDEF123456', uri: 'otpauth://x' } },
    error: null,
  })
  authMock.mfa.challengeAndVerify.mockResolvedValue({ data: {}, error: null })
  const user = userEvent.setup()
  renderApp(<App />, '/settings')
  await user.click(await screen.findByRole('button', { name: 'Set up two-step verification' }))
  expect(await screen.findByRole('img', { name: 'QR code for your authenticator app' })).toBeInTheDocument()
  expect(screen.getByText('ABCDEF123456')).toBeInTheDocument()
  authMock.mfa.listFactors.mockResolvedValue({ data: { all: [{ id: 'f1', factor_type: 'totp', status: 'verified' }] }, error: null })
  await user.type(screen.getByLabelText('2. Enter the 6-digit code from the app'), '654321')
  await user.click(screen.getByRole('button', { name: 'Turn on' }))
  expect(authMock.mfa.challengeAndVerify).toHaveBeenCalledWith({ factorId: 'f1', code: '654321' })
  expect(await screen.findByText(/Two-step verification is on/)).toBeInTheDocument()
  expect(await screen.findByRole('button', { name: 'Turn off two-step verification' })).toBeInTheDocument()
})

test('audio retention: shows the current choice and saves a new one (PRV-01)', async () => {
  api.updateRetention.mockResolvedValue({ ...profile, audio_retention_days: 7 })
  const user = userEvent.setup()
  renderApp(<App />, '/settings')
  const section = await screen.findByRole('region', { name: 'Audio retention' })
  expect(within(section).getByRole('radio', { name: '30 days (default)' })).toBeChecked()
  await user.click(within(section).getByRole('radio', { name: '7 days' }))
  expect(api.updateRetention).toHaveBeenCalledWith(7)
  expect(await within(section).findByText('Saved')).toBeInTheDocument()
  expect(within(section).getByRole('radio', { name: '7 days' })).toBeChecked()
})

test('email reminders can be turned off (ENG-01)', async () => {
  api.updateReminders.mockResolvedValue({ ...profile, reminders_enabled: false })
  const user = userEvent.setup()
  renderApp(<App />, '/settings')
  const section = await screen.findByRole('region', { name: 'Email reminders' })
  const box = within(section).getByRole('checkbox', { name: /Email me at 8:00/ })
  expect(box).toBeChecked()
  await user.click(box)
  expect(api.updateReminders).toHaveBeenCalledWith(false)
  expect(await within(section).findByText('Saved')).toBeInTheDocument()
})

test('download my data saves the JSON file (PRV-03)', async () => {
  api.downloadMyData.mockResolvedValue({ blob: new Blob(['{}']), filename: 'meetwise-data-2026-11-15.json' })
  const createUrl = vi.fn(() => 'blob:x')
  Object.assign(URL, { createObjectURL: createUrl, revokeObjectURL: vi.fn() })
  const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
  const user = userEvent.setup()
  renderApp(<App />, '/settings')
  await user.click(await screen.findByRole('button', { name: 'Download my data' }))
  expect(await screen.findByText('Downloaded')).toBeInTheDocument()
  expect(api.downloadMyData).toHaveBeenCalled()
  expect(createUrl).toHaveBeenCalled()
  expect(click).toHaveBeenCalled()
  click.mockRestore()
})
