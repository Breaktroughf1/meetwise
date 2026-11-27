import { SUPABASE_ANON_KEY, supabase } from './supabase'
import type {
  ActionItem,
  Analysis,
  Decision,
  MeetingCreated,
  MeetingDetail,
  MeetingStatus,
  MeetingSummary,
  MeetingTemplate,
  Segment,
  Task,
  TaskStatus,
  WorkspaceDetail,
  WorkspaceInvite,
  WorkspaceSummary,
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
    if (res.status === 403 && e.code === 'E-AUTH-09' && window.location.pathname !== '/welcome') {
      // AUTH-06: a Google sign-up must confirm 18+ and the privacy notice first.
      window.location.assign('/welcome')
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
  sourceType: 'audio' | 'video' | 'transcript_file' | 'pasted_text'
  consent: boolean
  file?: File | null
  text?: string
  workspaceId?: string | null // TEAM-03: null/undefined = personal
  template?: string
  seriesId?: string | null
}

type XhrResult = { status: number; body: unknown }

/** XHR so uploads can report progress (fetch has no upload progress events). */
function xhrSend(
  method: string,
  url: string,
  headers: Record<string, string>,
  body: XMLHttpRequestBodyInit,
  onProgress?: (percent: number) => void,
): Promise<XhrResult> {
  return new Promise<XhrResult>((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open(method, url)
    for (const [k, v] of Object.entries(headers)) xhr.setRequestHeader(k, v)
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable && onProgress) onProgress(Math.round((e.loaded / e.total) * 100))
    }
    xhr.onerror = () => reject(new ApiError(0, 'E-GEN-01', 'Something went wrong. Reference: -.'))
    xhr.onload = () => {
      let parsed: unknown = null
      try {
        parsed = JSON.parse(xhr.responseText)
      } catch {
        /* non-JSON */
      }
      resolve({ status: xhr.status, body: parsed })
    }
    xhr.send(body)
  })
}

function apiErrorFrom({ status, body }: XhrResult): ApiError {
  const e = (body as ErrorBody | null)?.error ?? {}
  return new ApiError(
    status,
    e.code ?? 'E-GEN-01',
    e.message ?? 'Something went wrong. Reference: -.',
    e.request_id,
    e.fields,
  )
}

type UploadTicket = { id: string; upload_url: string; expires_in: number }

/** DD-02: audio goes straight to storage with a one-time signed URL; the API never receives
 * the file. 1) ask the API for the URL, 2) PUT the file there, 3) ask the API to check it. */
async function uploadAudioDirect(
  input: NewMeetingInput,
  file: File,
  onProgress?: (percent: number) => void,
): Promise<MeetingCreated> {
  const ticket = await apiFetch<UploadTicket>('/api/meetings/uploads', {
    method: 'POST',
    body: JSON.stringify({
      title: input.title,
      meeting_date: input.meetingDate,
      consent: input.consent,
      participants: input.participants,
      terms: input.terms ?? [],
      filename: file.name,
      content_type: file.type || null,
      size_bytes: file.size,
      workspace_id: input.workspaceId || null,
      source_type: input.sourceType,
      template: input.template || 'general',
      series_id: input.seriesId || null,
    }),
  })
  const target = new URL(ticket.upload_url, window.location.origin)
  const headers: Record<string, string> = { 'Content-Type': file.type || 'application/octet-stream' }
  if (target.origin !== window.location.origin) {
    // Supabase's gateway expects the public anon key; the one-time token authorises the upload.
    headers.apikey = SUPABASE_ANON_KEY
    headers.Authorization = `Bearer ${SUPABASE_ANON_KEY}`
  }
  const put = await xhrSend('PUT', target.toString(), headers, file, onProgress)
  if (put.status < 200 || put.status >= 300) throw apiErrorFrom({ status: put.status, body: null })
  return apiFetch<MeetingCreated>(`/api/meetings/${ticket.id}/finalize`, { method: 'POST' })
}

/** Creates a meeting: audio by direct upload (DD-02), transcripts and pasted text in one request. */
export async function createMeeting(
  input: NewMeetingInput,
  onProgress?: (percent: number) => void,
): Promise<MeetingCreated> {
  if ((input.sourceType === 'audio' || input.sourceType === 'video') && input.file)
    return uploadAudioDirect(input, input.file, onProgress)

  const form = new FormData()
  form.set('title', input.title)
  form.set('meeting_date', input.meetingDate)
  form.set('source_type', input.sourceType)
  form.set('consent', String(input.consent))
  if (input.workspaceId) form.set('workspace_id', input.workspaceId)
  if (input.template) form.set('template', input.template)
  if (input.seriesId) form.set('series_id', input.seriesId)
  for (const p of input.participants) form.append('participants', p)
  if (input.sourceType === 'pasted_text') form.set('text', input.text ?? '')
  else if (input.file) form.set('file', input.file)

  const result = await xhrSend('POST', `${BASE_URL}/api/meetings`, await authHeader(), form, onProgress)
  if (result.status >= 200 && result.status < 300) return result.body as MeetingCreated
  if (result.status === 401) void handleSessionExpired()
  throw apiErrorFrom(result)
}


export const getMeeting = (id: string) => apiFetch<MeetingDetail>(`/api/meetings/${id}`)
export const getMeetingStatus = (id: string) =>
  apiFetch<MeetingStatus>(`/api/meetings/${id}/status`)
export const getTranscript = (id: string) =>
  apiFetch<{ segments: Segment[] }>(`/api/meetings/${id}/transcript`)
/** REV-05: new text for some segments; the original text is always kept. */
export const editTranscript = (id: string, segments: { idx: number; text: string }[]) =>
  apiFetch<{ segments: Segment[] }>(`/api/meetings/${id}/transcript`, {
    method: 'PATCH',
    body: JSON.stringify({ segments }),
  })
/** Rename the meeting or its speakers (STT-04); an empty name removes a mapping. */
export const updateMeeting = (
  id: string,
  patch: { title?: string; speaker_names?: Record<string, string>; workspace_id?: string },
) =>
  apiFetch<MeetingDetail>(`/api/meetings/${id}`, { method: 'PATCH', body: JSON.stringify(patch) })
export type TaskExportPlatform = 'github' | 'linear' | 'jira' | 'markdown'

export type TaskExportResponse = {
  platform: string
  items: Array<{
    title: string
    body: string
    labels: string[]
    assignee: string | null
    due_date: string | null
  }>
  raw_markdown: string
}

export const exportMeetingTasks = (meetingId: string, platform: TaskExportPlatform, taskIds?: string[]) =>
  apiFetch<TaskExportResponse>(`/api/meetings/${meetingId}/export-tasks`, {
    method: 'POST',
    body: JSON.stringify({ platform, task_ids: taskIds }),
  })

export type FollowUpEmailResponse = {
  subject: string
  body_text: string
  recipients: string[]
  sent: boolean
}

export const generateFollowUpEmail = (meetingId: string, sendEmail = false, recipients?: string[]) =>
  apiFetch<FollowUpEmailResponse>(`/api/meetings/${meetingId}/follow-up`, {
    method: 'POST',
    body: JSON.stringify({ send_email: sendEmail, recipients }),
  })

export const retryMeeting = (id: string) =>
  apiFetch<MeetingStatus>(`/api/meetings/${id}/retry`, { method: 'POST' })
/** AI-11: re-run the analysis; unconfirmed, unedited AI items are replaced (BR-14). */
export const regenerateMeeting = (id: string) =>
  apiFetch<MeetingStatus>(`/api/meetings/${id}/regenerate`, { method: 'POST' })
export type MeetingFilters = { q?: string; from?: string; to?: string; content?: string; space?: string; template?: string }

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
  owner_user_id: string | null // TEAM-04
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

/** REV-02: edit sections of the current analysis; each sent section is marked edited. */
export const patchAnalysis = (
  meetingId: string,
  patch: Partial<Pick<Analysis, 'overview' | 'key_points' | 'open_questions'>>,
) =>
  apiFetch<Analysis>(`/api/meetings/${meetingId}/analysis`, {
    method: 'PATCH',
    body: JSON.stringify(patch),
  })

export const createDecision = (meetingId: string, decisionText: string) =>
  apiFetch<Decision>(`/api/meetings/${meetingId}/decisions`, {
    method: 'POST',
    body: JSON.stringify({ decision_text: decisionText }),
  })

export const editDecision = (meetingId: string, decisionId: string, decisionText: string) =>
  apiFetch<Decision>(`/api/meetings/${meetingId}/decisions/${decisionId}`, {
    method: 'PATCH',
    body: JSON.stringify({ decision_text: decisionText }),
  })

export const deleteDecision = (meetingId: string, decisionId: string) =>
  apiFetch<void>(`/api/meetings/${meetingId}/decisions/${decisionId}`, { method: 'DELETE' })

export type Dashboard = {
  meetings: number
  open_tasks: number
  overdue: number
  recent: MeetingSummary[]
  by_template?: Record<string, number>
}

export const getDashboard = (template?: string) =>
  apiFetch<Dashboard>(`/api/dashboard${query({ template })}`)

export type TemplateInput = {
  name: string
  description?: string
  instructions: string
  slug?: string
}

export type TemplatePatch = Partial<{
  name: string
  description: string
  instructions: string
}>

export const listTemplates = () =>
  apiFetch<{ items: MeetingTemplate[] }>('/api/templates')

export const createTemplate = (input: TemplateInput) =>
  apiFetch<MeetingTemplate>('/api/templates', {
    method: 'POST',
    body: JSON.stringify(input),
  })

export const updateTemplate = (id: string, patch: TemplatePatch) =>
  apiFetch<MeetingTemplate>(`/api/templates/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(patch),
  })

export const deleteTemplate = (id: string) =>
  apiFetch<void>(`/api/templates/${id}`, { method: 'DELETE' })

export const deleteMeeting = (id: string) =>
  apiFetch<void>(`/api/meetings/${id}`, { method: 'DELETE' })

export type ExportFormat = 'md' | 'pdf' | 'chat'
const EXPORT_FALLBACK_NAME: Record<ExportFormat, string> = {
  md: 'meetwise-notes.md',
  pdf: 'meeting-notes.pdf',
  chat: 'meetwise-notes.txt',
}

/** GET a file from the API with the user's session; the server's suggested file name, else `fallback`. */
async function fetchFile(path: string, fallback: string): Promise<{ blob: Blob; filename: string }> {
  const res = await fetch(`${BASE_URL}${path}`, { headers: await authHeader() })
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
  return { blob: await res.blob(), filename: match?.[1] ?? fallback }
}

/** Export (FSD §6, S-09): Markdown, PDF or chat text, plus the server's suggested file name. */
export function exportMeeting(
  id: string,
  format: ExportFormat,
  includeUnconfirmed = true,
): Promise<{ blob: Blob; filename: string }> {
  const qs = `format=${format}${includeUnconfirmed ? '' : '&include_unconfirmed=false'}`
  return fetchFile(`/api/meetings/${id}/export?${qs}`, EXPORT_FALLBACK_NAME[format])
}

/** ENG-04: the user's sample meeting (created on first use). */
export const openSampleMeeting = () => apiFetch<{ id: string }>('/api/me/sample-meeting', { method: 'POST' })

export type WaitlistPlan = 'student' | 'pro' | 'team'
export type WaitlistEntry = { plan: WaitlistPlan; billing: 'monthly' | 'yearly'; note: string | null; created_at: string }
/** ENG-05 pricing waitlist (no payment). */
export const getWaitlist = () => apiFetch<WaitlistEntry | null>('/api/waitlist')
export const joinWaitlist = (plan: WaitlistPlan, billing: 'monthly' | 'yearly') =>
  apiFetch<WaitlistEntry>('/api/waitlist', { method: 'PUT', body: JSON.stringify({ plan, billing }) })
export const leaveWaitlist = () => apiFetch<void>('/api/waitlist', { method: 'DELETE' })

type WeekRow = {
  week: string
  active_users: number
  signed_up: number
  meeting_created: number
  processing_completed: number
  processing_failed: number
  notes_viewed: number
  export: number
}
export type Metrics = {
  days: number
  totals: Record<string, number>
  active_users: number
  weekly: WeekRow[]
  processing: { completed: number; failed: number; success_rate: number | null; failures_by_code: Record<string, number> }
  activation: { signed_up: number; created_a_meeting: number }
  meetings_by_source: Record<string, number>
  meetings_by_duration: Record<string, number>
  exports_by_format: Record<string, number>
  feedback: Record<string, number>
  item_edits_by_field: Record<string, number>
  trust: { confirmed: number; edited: number; deleted: number }
  waitlist: Record<string, number>
}
/** M8 analytics dashboard (admins only; 404 for everyone else). */
export const getMetrics = (days: number) => apiFetch<Metrics>(`/api/admin/metrics?days=${days}`)

/** PRV-03 Download my data: one JSON file with the profile and every meeting the user owns. */
export const downloadMyData = () => fetchFile('/api/me/export', 'meetwise-data.json')

/** Markdown export as text (EXP-02). */
export async function exportMarkdown(
  id: string,
  includeUnconfirmed = true,
): Promise<{ text: string; filename: string }> {
  const { blob, filename } = await exportMeeting(id, 'md', includeUnconfirmed)
  return { text: await blob.text(), filename }
}

/** Chat-friendly text (EXP-03). */
export async function exportChatText(id: string, includeUnconfirmed = true): Promise<string> {
  return (await exportMeeting(id, 'chat', includeUnconfirmed)).blob.text()
}

export type Profile = {
  id: string
  email: string | null
  display_name: string | null
  created_at: string
  meetings: number
  audio_retention_days: RetentionDays
  reminders_enabled: boolean
  is_admin?: boolean
}
/** PRV-01: days after processing until audio is deleted; -1 keeps it. */
export type RetentionDays = 7 | 30 | -1
export const getMe = () => apiFetch<Profile>('/api/me')
export const updateMe = (display_name: string | null) =>
  apiFetch<Profile>('/api/me', { method: 'PATCH', body: JSON.stringify({ display_name }) })
export const updateRetention = (audio_retention_days: RetentionDays) =>
  apiFetch<Profile>('/api/me', { method: 'PATCH', body: JSON.stringify({ audio_retention_days }) })
export const deleteMe = () =>
  apiFetch<void>('/api/me', { method: 'DELETE', body: JSON.stringify({ confirm: 'DELETE' }) })

export type TaskFilters = { status?: string; owner?: string; due?: string; assigned?: 'true' }
export const listTasks = (filters: TaskFilters = {}) =>
  apiFetch<{ items: Task[] }>(`/api/action-items${query(filters)}`)

// Team workspaces (TEAM-01..04, S-11)
export const listWorkspaces = () => apiFetch<WorkspaceSummary[]>('/api/workspaces')
export const createWorkspace = (name: string) =>
  apiFetch<WorkspaceSummary>('/api/workspaces', { method: 'POST', body: JSON.stringify({ name }) })
export const getWorkspace = (id: string) => apiFetch<WorkspaceDetail>(`/api/workspaces/${id}`)
export const createInvite = (id: string, email: string) =>
  apiFetch<WorkspaceInvite & { token: string; emailed: boolean }>(`/api/workspaces/${id}/invites`, {
    method: 'POST',
    body: JSON.stringify({ email }),
  })
export const revokeInvite = (id: string, inviteId: string) =>
  apiFetch<void>(`/api/workspaces/${id}/invites/${inviteId}`, { method: 'DELETE' })
export const removeMember = (id: string, userId: string) =>
  apiFetch<void>(`/api/workspaces/${id}/members/${userId}`, { method: 'DELETE' })
export const acceptInvite = (token: string) =>
  apiFetch<{ workspace_id: string }>('/api/workspace-invites/accept', {
    method: 'POST',
    body: JSON.stringify({ token }),
  })

/** AUTH-06 Welcome step: creates the profile of a Google sign-up. */
export const completeOnboarding = (privacyNoticeVersion: string) =>
  apiFetch<void>('/api/me/onboarding', {
    method: 'POST',
    body: JSON.stringify({ adult_confirmed: true, privacy_notice_version: privacyNoticeVersion }),
  })

// SRCH-01 / SRCH-02 (S-13 Ask)
export type SearchHit = {
  meeting_id: string
  title: string
  meeting_date: string
  segment_idx: number
  start_ms: number | null
  speaker: string | null
  text: string
  score: number
}
export const semanticSearch = (q: string) =>
  apiFetch<{ items: SearchHit[] }>(`/api/search${query({ q })}`)
export type AskAnswer = { found: boolean; answer: string; citations: SearchHit[]; prompt_version: string }
export const askMeetings = (question: string) =>
  apiFetch<AskAnswer>('/api/ask', { method: 'POST', body: JSON.stringify({ question }) })

// EXP-04 share links (S-12)
export type ShareLink = { id: string; expires_at: string; created_at: string }
export const listShareLinks = (meetingId: string) =>
  apiFetch<ShareLink[]>(`/api/meetings/${meetingId}/share-links`)
export const createShareLink = (meetingId: string, days: 1 | 7 | 30) =>
  apiFetch<ShareLink & { token: string }>(`/api/meetings/${meetingId}/share-links`, {
    method: 'POST',
    body: JSON.stringify({ days }),
  })
export const revokeShareLink = (meetingId: string, linkId: string) =>
  apiFetch<void>(`/api/meetings/${meetingId}/share-links/${linkId}`, { method: 'DELETE' })
export type SharedNotes = {
  title: string
  meeting_date: string
  duration_seconds: number | null
  overview: string
  key_points: { topic: string; points: string[] }[]
  decisions: { decision_text: string; confirmed: boolean }[]
  action_items: {
    task_text: string
    owner: string | null
    due_date: string | null
    due_date_text: string | null
    status: TaskStatus
    confirmed: boolean
  }[]
  open_questions: string[]
  expires_at: string
}
/** Public: no session, no Authorization header. */
export async function getSharedNotes(token: string): Promise<SharedNotes> {
  const res = await fetch(`${BASE_URL}/api/shared/${encodeURIComponent(token)}`)
  if (!res.ok) throw new ApiError(res.status, res.status === 404 ? 'E-GEN-02' : 'E-GEN-01', "We couldn't find that.")
  return (await res.json()) as SharedNotes
}

// ENG-02 feedback
export type Feedback = { rating: 'up' | 'down'; comment: string | null }
export const getFeedback = (meetingId: string) => apiFetch<Feedback | null>(`/api/meetings/${meetingId}/feedback`)
export const sendFeedback = (meetingId: string, body: Feedback) =>
  apiFetch<Feedback>(`/api/meetings/${meetingId}/feedback`, { method: 'PUT', body: JSON.stringify(body) })

// ENG-01 reminders
export const updateReminders = (reminders_enabled: boolean) =>
  apiFetch<Profile>('/api/me', { method: 'PATCH', body: JSON.stringify({ reminders_enabled }) })
/** Public: the signed link from the email (no session needed). */
export async function unsubscribeReminders(u: string, t: string): Promise<void> {
  const res = await fetch(`${BASE_URL}/api/reminders/unsubscribe`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ u, t }),
  })
  if (!res.ok) throw new ApiError(res.status, 'E-GEN-02', "We couldn't find that.")
}
