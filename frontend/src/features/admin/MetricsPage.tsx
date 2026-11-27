import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Alert, LoadingRegion, Page, PageHeader, SelectField, Skeleton } from '../../components/ui'
import { ApiError, getMetrics, type Metrics } from '../../lib/api'
import { NotFoundPage } from '../../pages/NotFoundPage'

const RANGES = [7, 30, 90, 180] as const

function Tile({ label, value, detail }: { label: string; value: string; detail?: string }) {
  return (
    <div className="rounded-lg bg-surface p-4 shadow-1">
      <p className="text-small text-muted">{label}</p>
      <p className="mt-1 text-display font-semibold tabular-nums">{value}</p>
      {detail && <p className="mt-1 text-caption text-muted">{detail}</p>}
    </div>
  )
}

function Counts({ title, rows }: { title: string; rows: Record<string, number> }) {
  const entries = Object.entries(rows).sort((x, y) => y[1] - x[1])
  return (
    <section className="rounded-lg bg-surface p-4 shadow-1">
      <h2 className="text-body font-semibold">{title}</h2>
      {entries.length === 0 ? (
        <p className="mt-2 text-small text-muted">No data yet.</p>
      ) : (
        <table className="mt-2 w-full text-small">
          <tbody>
            {entries.map(([k, n]) => (
              <tr key={k} className="border-t border-border">
                <th scope="row" className="py-1 text-left font-normal text-text">
                  {k}
                </th>
                <td className="py-1 text-right tabular-nums">{n}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}

const pct = (n: number, d: number) => (d ? `${Math.round((100 * n) / d)}%` : '–')

function Dashboard({ m }: { m: Metrics }) {
  const t = m.totals
  const waitlistTotal = Object.values(m.waitlist).reduce((a, b) => a + b, 0)
  const up = m.feedback.up ?? 0
  const down = m.feedback.down ?? 0
  return (
    <>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label="Active users" value={String(m.active_users)} detail="Distinct people with any event" />
        <Tile
          label="Meetings created"
          value={String(t.meeting_created ?? 0)}
          detail={`${t.signed_up ?? 0} sign-ups; ${pct(m.activation.created_a_meeting, m.activation.signed_up)} of them created a meeting`}
        />
        <Tile
          label="Processing success"
          value={m.processing.success_rate == null ? '–' : `${Math.round(m.processing.success_rate * 100)}%`}
          detail={`${m.processing.completed} completed, ${m.processing.failed} failed`}
        />
        <Tile label="Waitlist" value={String(waitlistTotal)} detail="People who would pay (H4: 10 or more)" />
      </div>

      <section className="overflow-x-auto rounded-lg border border-border bg-surface p-4">
        <h2 className="text-body font-semibold">By week</h2>
        <p className="mt-1 text-caption text-muted md:hidden">Scroll sideways to see every column.</p>
        <table className="mt-2 w-full min-w-160 text-small">
          <thead>
            <tr className="text-left text-muted">
              <th scope="col" className="py-1 font-medium">Week of</th>
              {['Active users', 'Sign-ups', 'Meetings', 'Completed', 'Failed', 'Notes viewed', 'Exports'].map((h) => (
                <th key={h} scope="col" className="py-1 text-right font-medium">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {m.weekly.map((w) => (
              <tr key={w.week} className="border-t border-border tabular-nums">
                <th scope="row" className="py-1 text-left font-normal">
                  {w.week}
                </th>
                {[w.active_users, w.signed_up, w.meeting_created, w.processing_completed, w.processing_failed, w.notes_viewed, w.export].map(
                  (n, i) => (
                    <td key={i} className="py-1 text-right">
                      {n}
                    </td>
                  ),
                )}
              </tr>
            ))}
            {m.weekly.length === 0 && (
              <tr>
                <td colSpan={8} className="py-2 text-muted">
                  No data yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </section>

      <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
        <Counts title="Meetings by source (H2)" rows={m.meetings_by_source} />
        <Counts title="Meetings by length" rows={m.meetings_by_duration} />
        <Counts title="Processing failures by error" rows={m.processing.failures_by_code} />
        <Counts title="Exports by format" rows={m.exports_by_format} />
        <Counts
          title="Trust: AI items"
          rows={{ confirmed: m.trust.confirmed, edited: m.trust.edited, deleted: m.trust.deleted }}
        />
        <Counts title="Edits by field" rows={m.item_edits_by_field} />
        <Counts title={`Feedback (${pct(up, up + down)} helpful)`} rows={m.feedback} />
        <Counts title="Waitlist by plan" rows={m.waitlist} />
      </div>
    </>
  )
}

/** M8 analytics dashboard: aggregate, content-free counts for admins (ADMIN_USER_IDS). */
export function MetricsPage() {
  const [days, setDays] = useState<(typeof RANGES)[number]>(30)
  const { data, isLoading, error } = useQuery({
    queryKey: ['metrics', days],
    queryFn: () => getMetrics(days),
    retry: (count, e) => !(e instanceof ApiError && e.status === 404) && count < 1, // not an admin
  })
  if (error instanceof ApiError && error.status === 404) return <NotFoundPage />
  return (
    <Page width="wide" labelledBy="metrics-title" className="space-y-6">
      <PageHeader
        id="metrics-title"
        title="Metrics"
        description="Counts only, from events without meeting content."
        actions={
          <SelectField
            label="Period"
            className="w-44"
            value={days}
            onChange={(e) => setDays(Number(e.target.value) as (typeof RANGES)[number])}
          >
            {RANGES.map((d) => (
              <option key={d} value={d}>
                Last {d} days
              </option>
            ))}
          </SelectField>
        }
      />
      {isLoading && (
        <LoadingRegion label="Loading metrics" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="rounded-lg bg-surface p-4 shadow-1">
              <Skeleton className="h-4 w-24" />
              <Skeleton className="mt-3 h-8 w-16" />
            </div>
          ))}
        </LoadingRegion>
      )}
      {error && !(error instanceof ApiError && error.status === 404) && (
        <Alert kind="error">{(error as Error).message}</Alert>
      )}
      {data && <Dashboard m={data} />}
    </Page>
  )
}
