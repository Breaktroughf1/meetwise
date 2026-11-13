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

// ---------- DD-02: direct audio upload ----------

class FakeXhr {
  static calls: { method: string; url: string; headers: Record<string, string>; body: unknown }[] = []
  static status = 200
  method = ''
  url = ''
  headers: Record<string, string> = {}
  status = 0
  responseText = ''
  upload: { onprogress: ((e: { lengthComputable: boolean; loaded: number; total: number }) => void) | null } = {
    onprogress: null,
  }
  onload: (() => void) | null = null
  onerror: (() => void) | null = null
  open(method: string, url: string) {
    this.method = method
    this.url = url
  }
  setRequestHeader(k: string, v: string) {
    this.headers[k] = v
  }
  send(body: unknown) {
    FakeXhr.calls.push({ method: this.method, url: this.url, headers: this.headers, body })
    this.upload.onprogress?.({ lengthComputable: true, loaded: 5, total: 10 })
    this.status = FakeXhr.status
    this.responseText = '{"Key":"x"}'
    this.onload?.()
  }
}

const audioInput = (file: File) => ({
  title: 'Sprint',
  meetingDate: '2026-11-14',
  participants: ['Priya'],
  terms: ['Supabase'],
  sourceType: 'audio' as const,
  consent: true,
  file,
})

test('audio goes to storage with the signed URL, then the API finalises it', async () => {
  const { createMeeting } = await import('./api')
  FakeXhr.calls = []
  FakeXhr.status = 200
  vi.stubGlobal('XMLHttpRequest', FakeXhr)
  fetchMock
    .mockResolvedValueOnce(json(201, { id: 'm1', upload_url: '/storage/v1/object/upload/sign/meeting-audio/u/m1/a.mp3?token=t', expires_in: 7200 }))
    .mockResolvedValueOnce(json(200, { id: 'm1', status: 'uploaded' }))
  const file = new File(['ID3'], 'demo.mp3', { type: 'audio/mpeg' })
  const progress: number[] = []
  await expect(createMeeting(audioInput(file), (p) => progress.push(p))).resolves.toEqual({ id: 'm1', status: 'uploaded' })

  const [ticketUrl, ticketInit] = fetchMock.mock.calls[0]!
  expect(String(ticketUrl)).toMatch(/\/api\/meetings\/uploads$/)
  expect(JSON.parse(ticketInit.body)).toMatchObject({ filename: 'demo.mp3', content_type: 'audio/mpeg', size_bytes: 3, terms: ['Supabase'] })
  expect(FakeXhr.calls).toHaveLength(1)
  const put = FakeXhr.calls[0]!
  expect(put.method).toBe('PUT')
  expect(put.url).toBe(`${window.location.origin}/storage/v1/object/upload/sign/meeting-audio/u/m1/a.mp3?token=t`)
  expect(put.headers.Authorization).toBeUndefined() // same origin: no keys sent along
  expect(put.body).toBe(file)
  expect(progress).toEqual([50])
  expect(String(fetchMock.mock.calls[1]![0])).toMatch(/\/api\/meetings\/m1\/finalize$/)
})

test('a failed storage upload is reported and nothing is finalised', async () => {
  const { createMeeting } = await import('./api')
  FakeXhr.calls = []
  FakeXhr.status = 400
  vi.stubGlobal('XMLHttpRequest', FakeXhr)
  fetchMock.mockResolvedValueOnce(json(201, { id: 'm2', upload_url: '/storage/v1/object/upload/sign/x?token=t', expires_in: 7200 }))
  const file = new File(['ID3'], 'demo.mp3', { type: 'audio/mpeg' })
  await expect(createMeeting(audioInput(file))).rejects.toMatchObject({ status: 400, code: 'E-GEN-01' })
  expect(fetchMock).toHaveBeenCalledTimes(1) // no finalise call
})
