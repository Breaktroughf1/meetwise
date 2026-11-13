import { supabase } from './supabase'
import type {
  ActionItem,
  Decision,
  MeetingCreated,
  MeetingDetail,
  MeetingStatus,
  MeetingSummary,
  Segment,
  Task,
  TaskStatus,
} from './types'

// An empty VITE_API_BASE_URL means same origin: requests go to /api/... on the page's own host.
const BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000').replace(/\/$/, '')

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly requestId: string | undefined
  readonly fields: string[] | undefined

  constructor(status: number, code: string, message: string, requestId?: string, fields?: string[]) {
    super(message)
    this.status = status
    this.code = code
    this.requestId = requestId
    this.fields = fields
  }
}

type ErrorBody = {
  error?: { code?: string; message?: string; request_id?: string; fields?: string[] }
}

async function authHeader(): Promise<Record<string, string>> {
  const { data } = await supabase.auth.getSession()
  const token = data.session?.access_token
  return token ? { Authorization: `Bearer ${token}` } : {}
}

export const SESSION_EXPIRED_KEY = 'meetwise.sessionExpired'

/** The API said the session is no longer valid even after a refresh: sign out locally so the
 * protected routes send the user to sign in, with E-AUTH-04 shown there. */
export async function handleSessionExpired(): Promise<void> {
  try {
    sessionStorage.setItem(SESSION_EXPIRED_KEY, '1')
  } catch {
    /* storage unavailable */
  }
  await supabase.auth.signOut({ scope: 'local' })
}

export async function apiFetch<T>(path: string, init: RequestInit = {}, retried = false): Promise<T> {
  const headers = new Headers(init.headers)
  for (const [k, v] of Object.entries(await authHeader())) headers.set(k, v)
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  let res: Response
  try {
    res = await fetch(`${BASE_URL}${path}`, { ...init, headers })
  } catch {
    throw new ApiError(0, 'E-GEN-01', 'Something went wrong. Reference: -.')
  }
  if (res.status === 401 && !retried) {
    // The access token may just have expired: refresh once and retry, else sign out.
    const { data } = await supabase.auth.refreshSession()
    if (data.session) return apiFetch<T>(path, init, true)
    await handleSessionExpired()
  } else if (res.status === 401) {
    await handleSessionExpired()
  }
  if (!res.ok) {
    let body: ErrorBody = {}
    try {
      body = (await res.json()) as ErrorBody
    } catch {
      /* non-JSON error */
    }
    const e = body.error ?? {}
    if (res.status === 403 && e.code === 'E-AUTH-05') {
      // Two-step verification was turned on elsewhere: refreshing loads the current factors and
      // the route guard then sends the user to /mfa (RR-5).
      await supabase.auth.refreshSession()
    }
    throw new ApiError(
      res.status,
      e.code ?? 'E-GEN-01',
      e.message ?? 'Something went wrong. Reference: -.',
      e.request_id,
      e.fields,
    )
  }
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

export type Health = {
  status: string
  version: string
  mode?: 'demo' | 'live'
  llm_tier?: 'free' | 'paid' | null
}

export function getHealth(): Promise<Health> {
  return apiFetch<Health>('/api/health')
}

// ---------- meetings ----------

export type NewMeetingInput = {
  title: string
  meetingDate: string
  participants: string[]
  terms?: string[]
  sourceType: 'audio' | 'transcript_file' | 'pasted_text'
  consent: boolean
  file?: File | null
  text?: string
}

/** Multipart upload with progress (fetch has no upload progress events, so XHR is used). */
export async function createMeeting(
  input: NewMeetingInput,
  onProgress?: (percent: number) => void,
): Promise<MeetingCreated> {
  const form = new FormData()
  form.set('title', input.title)
  form.set('meeting_date', input.meetingDate)
  form.set('source_type', input.sourceType)
  form.set('consent', String(input.consent))
  for (const p of input.participants) form.append('participants', p)
  if (input.sourceType === 'audio') for (const t of input.terms ?? []) form.append('terms', t)
  if (input.sourceType === 'pasted_text') form.set('text', input.text ?? '')
  else if (input.file) form.set('file', input.file)

  const headers = await authHeader()
  return new Promise<MeetingCreated>((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', `${BASE_URL}/api/meetings`)
    for (const [k, v] of Object.entries(headers)) xhr.setRequestHeader(k, v)
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable && onProgress) onProgress(Math.round((e.loaded / e.total) * 100))
    }
    xhr.onerror = () => reject(new ApiError(0, 'E-GEN-01', 'Something went wrong. Reference: -.'))
    xhr.onload = () => {
      let body: unknown = null
      try {
        body = JSON.parse(xhr.responseText)
      } catch {
        /* non-JSON */
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(body as MeetingCreated)
        return
      }
      if (xhr.status === 401) void handleSessionExpired()
      const e = (body as ErrorBody | null)?.error ?? {}
      reject(
        new ApiError(
          xhr.status,
          e.code ?? 'E-GEN-01',
          e.message ?? 'Something went wrong. Reference: -.',
          e.request_id,
          e.fields,
        ),
      )
    }
    xhr.send(form)
  })
}


export const getMeeting = (id: string) => apiFetch<MeetingDetail>(`/api/meetings/${id}`)
export const getMeetingStatus = (id: string) =>
  apiFetch<MeetingStatus>(`/api/meetings/${id}/status`)
export const getTranscript = (id: string) =>
  apiFetch<{ segments: Segment[] }>(`/api/meetings/${id}/transcript`)
export const retryMeeting = (id: string) =>
  apiFetch<MeetingStatus>(`/api/meetings/${id}/retry`, { method: 'POST' })
export type MeetingFilters = { q?: string; from?: string; to?: string }

function query(params: Record<string, string | undefined>): string {
  const usp = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) if (v) usp.set(k, v)
  const qs = usp.toString()
  return qs ? `?${qs}` : ''
}

export const listMeetings = (filters: MeetingFilters = {}) =>
  apiFetch<{ items: MeetingSummary[] }>(`/api/meetings${query(filters)}`)

export type ActionItemPatch = Partial<{
  task_text: string
  owner: string | null
  due_date: string | null
  status: TaskStatus
  confirmed: boolean
}>

export const updateActionItem = (meetingId: string, itemId: string, patch: ActionItemPatch) =>
  apiFetch<ActionItem>(`/api/meetings/${meetingId}/action-items/${itemId}`, {
    method: 'PATCH',
    body: JSON.stringify(patch),
  })

export const createActionItem = (
  meetingId: string,
  body: { task_text: string; owner: string | null; due_date: string | null; status: TaskStatus },
) =>
  apiFetch<ActionItem>(`/api/meetings/${meetingId}/action-items`, {
    method: 'POST',
    body: JSON.stringify(body),
  })

export const deleteActionItem = (meetingId: string, itemId: string) =>
  apiFetch<void>(`/api/meetings/${meetingId}/action-items/${itemId}`, { method: 'DELETE' })

export const confirmDecision = (meetingId: string, decisionId: string) =>
  apiFetch<Decision>(`/api/meetings/${meetingId}/decisions/${decisionId}`, {
    method: 'PATCH',
    body: JSON.stringify({ confirmed: true }),
  })

export type Dashboard = {
  meetings: number
  open_tasks: number
  overdue: number
  recent: MeetingSummary[]
}

export const getDashboard = () => apiFetch<Dashboard>('/api/dashboard')

export const deleteMeeting = (id: string) =>
  apiFetch<void>(`/api/meetings/${id}`, { method: 'DELETE' })

/** Markdown export (FSD §6) as text plus the server's suggested file name. */
export async function exportMarkdown(id: string): Promise<{ text: string; filename: string }> {
  const res = await fetch(`${BASE_URL}/api/meetings/${id}/export?format=md`, {
    headers: await authHeader(),
  })
  if (!res.ok) {
    let body: ErrorBody = {}
    try {
      body = (await res.json()) as ErrorBody
    } catch {
      /* ignore */
    }
    throw new ApiError(res.status, body.error?.code ?? 'E-GEN-01', body.error?.message ?? 'Something went wrong. Reference: -.')
  }
  const match = /filename="([^"]+)"/.exec(res.headers.get('Content-Disposition') ?? '')
  return { text: await res.text(), filename: match?.[1] ?? 'meetwise-notes.md' }
}

export type Profile = {
  id: string
  email: string | null
  display_name: string | null
  created_at: string
  meetings: number
}
export const getMe = () => apiFetch<Profile>('/api/me')
export const updateMe = (display_name: string | null) =>
  apiFetch<Profile>('/api/me', { method: 'PATCH', body: JSON.stringify({ display_name }) })
export const deleteMe = () =>
  apiFetch<void>('/api/me', { method: 'DELETE', body: JSON.stringify({ confirm: 'DELETE' }) })

export type TaskFilters = { status?: string; owner?: string; due?: string }
export const listTasks = (filters: TaskFilters = {}) =>
  apiFetch<{ items: Task[] }>(`/api/action-items${query(filters)}`)
