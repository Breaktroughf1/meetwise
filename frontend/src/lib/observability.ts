// Error reporting (follow-up R-8). Off unless VITE_SENTRY_DSN is set; the SDK is loaded lazily.
// CLAUDE.md rule 2: no transcript text, notes, emails or tokens. No DOM/console breadcrumbs (they
// can contain AI text), no request bodies, no replay, no PII.

type SentryEvent = {
  exception?: { values?: { value?: string }[] }
  request?: { url?: string; headers?: Record<string, string>; data?: unknown; cookies?: unknown; query_string?: unknown }
  user?: Record<string, unknown>
  extra?: unknown
  message?: string
  breadcrumbs?: unknown
}
type Crumb = { category?: string; data?: Record<string, unknown>; message?: string }

const EMAIL = /[\w.+-]+@[\w-]+\.[\w.-]+/g
const JWT = /eyJ[\w-]+\.[\w-]+\.[\w-]*/g

export const clean = (s: string) => s.replace(EMAIL, '[email]').replace(JWT, '[token]').slice(0, 300)
const stripQuery = (url: string) => clean(url.split('?')[0] ?? '')

export function scrubEvent<T extends SentryEvent>(event: T): T {
  for (const v of event.exception?.values ?? []) if (v.value) v.value = clean(v.value)
  if (event.request) {
    delete event.request.data
    delete event.request.cookies
    delete event.request.query_string
    event.request.headers = {}
    if (event.request.url) event.request.url = stripQuery(event.request.url)
  }
  if (event.user) event.user = event.user.id ? { id: event.user.id } : {}
  if (event.message) event.message = clean(event.message)
  delete event.extra
  return event
}

export function scrubBreadcrumb(crumb: Crumb): Crumb | null {
  if (crumb.category === 'fetch' || crumb.category === 'xhr') {
    const d = crumb.data ?? {}
    return {
      category: crumb.category,
      data: { method: d.method, url: stripQuery(String(d.url ?? '')), status_code: d.status_code },
    }
  }
  if (crumb.category === 'navigation') {
    const d = crumb.data ?? {}
    return { category: 'navigation', data: { from: stripQuery(String(d.from ?? '')), to: stripQuery(String(d.to ?? '')) } }
  }
  return null // ui clicks, console, etc. may contain on-screen notes
}

export async function initSentry(dsn = import.meta.env.VITE_SENTRY_DSN): Promise<boolean> {
  if (!dsn) return false
  const Sentry = await import('@sentry/react')
  Sentry.init({
    dsn,
    environment: import.meta.env.MODE,
    // Collect nothing beyond the error itself (beforeSend/beforeBreadcrumb scrub again).
    dataCollection: {
      userInfo: false,
      cookies: false,
      httpHeaders: false,
      httpBodies: [],
      urlQueryParams: false,
      stackFrameVariables: false,
      frameContextLines: 0,
    },
    tracesSampleRate: 0,
    integrations: [Sentry.breadcrumbsIntegration({ dom: false, fetch: true, xhr: true, history: true })],
    beforeSend: (event) => scrubEvent(event as SentryEvent) as typeof event,
    beforeBreadcrumb: (crumb) => scrubBreadcrumb(crumb as Crumb) as typeof crumb | null,
  })
  return true
}
