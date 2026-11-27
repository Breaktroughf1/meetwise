import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../../App'
import { ApiError } from '../../lib/api'
import { renderApp } from '../../test/render'
import { setSession } from '../../test/supabaseMock'

vi.mock('../../lib/supabase', async () => {
  const { authMock } = await import('../../test/supabaseMock')
  return { supabase: { auth: authMock } }
})
const api = vi.hoisted(() => ({ unsubscribeReminders: vi.fn() }))
vi.mock('../../lib/api', async (orig) => ({ ...(await orig<typeof import('../../lib/api')>()), ...api }))

beforeEach(() => {
  vi.clearAllMocks()
  setSession(null)
})

test('unsubscribe needs a click and works without signing in (ENG-01)', async () => {
  api.unsubscribeReminders.mockResolvedValue(undefined)
  const user = userEvent.setup()
  renderApp(<App />, '/unsubscribe?u=u1&t=tok')
  expect(api.unsubscribeReminders).not.toHaveBeenCalled()
  await user.click(await screen.findByRole('button', { name: 'Stop reminder emails' }))
  expect(api.unsubscribeReminders).toHaveBeenCalledWith('u1', 'tok')
  expect(await screen.findByRole('status')).toHaveTextContent("You won't get reminder emails any more.")
})

test('an invalid link says so', async () => {
  api.unsubscribeReminders.mockRejectedValue(new ApiError(404, 'E-GEN-02', 'x'))
  const user = userEvent.setup()
  renderApp(<App />, '/unsubscribe?u=u1&t=bad')
  await user.click(await screen.findByRole('button', { name: 'Stop reminder emails' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('This link is not valid.')
})
