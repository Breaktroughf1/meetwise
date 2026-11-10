import { expect, test } from 'vitest'
import { initSentry, scrubBreadcrumb, scrubEvent } from './observability'

test('events lose bodies, headers, queries, emails and tokens', () => {
  const out = scrubEvent({
    exception: { values: [{ value: 'failed for priya@example.com with eyJa.eyJb.c' }] },
    request: {
      url: 'https://app.example/meetings/1?email=priya@example.com',
      headers: { Authorization: 'Bearer eyJa.eyJb.c' },
      data: { text: 'Ravi: secret' },
      cookies: 'sb=1',
      query_string: 'email=x',
    },
    user: { id: 'u1', email: 'priya@example.com' },
    extra: { transcript: 'Ravi: secret' },
  })
  const blob = JSON.stringify(out)
  for (const leaked of ['priya@example.com', 'eyJa', 'Ravi', 'sb=1', 'Bearer']) expect(blob).not.toContain(leaked)
  expect(out.request?.url).toBe('https://app.example/meetings/1')
  expect(out.user).toEqual({ id: 'u1' })
})

test('only fetch/xhr/navigation breadcrumbs survive, without queries', () => {
  expect(scrubBreadcrumb({ category: 'ui.click', message: 'button "Ravi: secret"' })).toBeNull()
  expect(scrubBreadcrumb({ category: 'console', message: 'Ravi: secret' })).toBeNull()
  expect(
    scrubBreadcrumb({ category: 'fetch', data: { method: 'GET', url: 'http://api/x?token=1', status_code: 200 } }),
  ).toEqual({ category: 'fetch', data: { method: 'GET', url: 'http://api/x', status_code: 200 } })
})

test('Sentry stays off without a DSN', async () => {
  expect(await initSentry('')).toBe(false)
})
