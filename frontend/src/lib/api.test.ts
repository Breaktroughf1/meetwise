import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { authMock, fakeSession, setSession } from '../test/supabaseMock'
import { apiFetch, ApiError, SESSION_EXPIRED_KEY } from './api'

vi.mock('./supabase', async () => {
  const { authMock } = await import('../test/supabaseMock')
  return { supabase: { auth: authMock } }
})

const fetchMock = vi.fn()
beforeEach(() => {
  vi.clearAllMocks()
  sessionStorage.clear()
  setSession(fakeSession)
  vi.stubGlobal('fetch', fetchMock)
})
afterEach(() => vi.unstubAllGlobals())

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
const expired = { error: { code: 'E-AUTH-04', message: 'Your session has expired. Please sign in again.' } }

test('a 401 refreshes the session once and retries', async () => {
  fetchMock.mockResolvedValueOnce(json(401, expired)).mockResolvedValueOnce(json(200, { ok: true }))
  authMock.refreshSession.mockResolvedValue({ data: { session: fakeSession } })
  await expect(apiFetch('/api/x')).resolves.toEqual({ ok: true })
  expect(fetchMock).toHaveBeenCalledTimes(2)
  expect(authMock.signOut).not.toHaveBeenCalled()
})

test('when refresh fails the user is signed out with E-AUTH-04 flagged', async () => {
  fetchMock.mockResolvedValue(json(401, expired))
  authMock.refreshSession.mockResolvedValue({ data: { session: null } })
  await expect(apiFetch('/api/x')).rejects.toBeInstanceOf(ApiError)
  expect(authMock.signOut).toHaveBeenCalledWith({ scope: 'local' })
  expect(sessionStorage.getItem(SESSION_EXPIRED_KEY)).toBe('1')
})
