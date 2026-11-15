import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../../App'
import { ApiError, type Metrics } from '../../lib/api'
import { renderApp } from '../../test/render'
import { fakeSession, setSession } from '../../test/supabaseMock'

vi.mock('../../lib/supabase', async () => {
  const { authMock } = await import('../../test/supabaseMock')
  return { supabase: { auth: authMock } }
})
const api = vi.hoisted(() => ({ getMetrics: vi.fn(), getHealth: vi.fn() }))
vi.mock('../../lib/api', async (orig) => ({ ...(await orig<typeof import('../../lib/api')>()), ...api }))

const metrics: Metrics = {
  days: 30,
  totals: { signed_up: 4, meeting_created: 6, export: 2 },
  active_users: 5,
  weekly: [{ week: '2026-11-09', active_users: 5, signed_up: 4, meeting_created: 6, processing_completed: 5, processing_failed: 1, notes_viewed: 9, export: 2 }],
  processing: { completed: 5, failed: 1, success_rate: 0.833, failures_by_code: { 'E-AI-02': 1 } },
  activation: { signed_up: 4, created_a_meeting: 3 },
  meetings_by_source: { audio: 2, pasted_text: 4 },
  meetings_by_duration: {},
  exports_by_format: { pdf: 2 },
  feedback: { up: 3, down: 1 },
  item_edits_by_field: {},
  trust: { confirmed: 7, edited: 2, deleted: 1 },
  waitlist: { 'student monthly': 2 },
}

beforeEach(() => {
  vi.clearAllMocks()
  setSession(fakeSession)
  api.getHealth.mockResolvedValue({ status: 'ok', version: 't', mode: 'live' })
})

test('admins see aggregate metrics and can change the period', async () => {
  api.getMetrics.mockResolvedValue(metrics)
  const user = userEvent.setup()
  renderApp(<App />, '/admin/metrics')
  expect(await screen.findByText('83%')).toBeInTheDocument()
  expect(screen.getByText('75% of them created a meeting', { exact: false })).toBeInTheDocument()
  const weekly = screen.getByRole('heading', { name: 'By week' }).closest('section')!
  expect(within(weekly).getByRole('rowheader', { name: '2026-11-09' })).toBeInTheDocument()
  expect(screen.getByRole('heading', { name: 'Feedback (75% helpful)' })).toBeInTheDocument()
  await user.selectOptions(screen.getByLabelText(/Period/), '90')
  expect(api.getMetrics).toHaveBeenLastCalledWith(90)
})

test('everyone else gets the not-found page', async () => {
  api.getMetrics.mockRejectedValue(new ApiError(404, 'E-GEN-02', "We couldn't find that."))
  renderApp(<App />, '/admin/metrics')
  expect(await screen.findByRole('heading', { name: /couldn.t find/i })).toBeInTheDocument()
})
