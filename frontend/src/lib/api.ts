import { supabase } from './supabase'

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

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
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
  if (!res.ok) {
    let body: ErrorBody = {}
    try {
      body = (await res.json()) as ErrorBody
    } catch {
      /* non-JSON error */
    }
    const e = body.error ?? {}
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

export type Health = { status: string; version: string }

export function getHealth(): Promise<Health> {
  return apiFetch<Health>('/api/health')
}
