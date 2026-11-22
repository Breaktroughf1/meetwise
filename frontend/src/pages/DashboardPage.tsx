import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { Spinner } from '../components/Spinner'
import { Alert } from '../components/ui'
import { MeetingsList } from '../features/meetings/MeetingsList'
import { GettingStarted } from '../features/onboarding/GettingStarted'
import { getDashboard } from '../lib/api'

const RUNNING = new Set(['uploaded', 'transcribing', 'analyzing'])

function StatCard({ label, value, icon, to }: { label: string; value: number; icon: string; to: string }) {
  return (
    <Link
      to={to}
      className="rounded-lg border border-border bg-surface p-4 hover:border-accent/40 hover:shadow-1"
    >
      <p className="flex items-center gap-2 text-small text-muted">
        <span aria-hidden="true">{icon}</span>
        {label}
      </p>
      <p className="mt-1 text-display font-semibold">{value}</p>
    </Link>
  )
}

export function DashboardPage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ['dashboard'],
    queryFn: getDashboard,
    // Live status for in-progress meetings (FSD S-03): refresh every 3 s while any is running.
    refetchInterval: (q) => (q.state.data?.recent.some((m) => RUNNING.has(m.status)) ? 3000 : false),
  })

  return (
    <section aria-labelledby="dash-title" className="space-y-6">
      <h1 id="dash-title" className="text-title font-semibold">
        Dashboard
      </h1>
      {isLoading && <Spinner label="Loading dashboard" />}
      {error && <Alert kind="error">{(error as Error).message}</Alert>}
      {data && (
        <>
          {data.recent.every((m) => m.is_sample) && <GettingStarted />}
          <div className="grid gap-3 sm:grid-cols-3">
            <StatCard label="Meetings" value={data.meetings} icon="▦" to="/meetings" />
            <StatCard label="Open tasks" value={data.open_tasks} icon="○" to="/tasks" />
            <StatCard label="Overdue" value={data.overdue} icon="⏰" to="/tasks?due=overdue" />
          </div>
          <div>
            <h2 className="mb-3 text-heading font-semibold">Recent meetings</h2>
            {data.recent.length === 0 ? (
              <div className="rounded-lg border border-dashed border-border-strong bg-surface p-10 text-center">
                <p className="text-muted">No meetings yet.</p>
                <Link
                  to="/meetings/new"
                  className="mt-4 inline-block rounded-md bg-accent px-4 py-2 text-small font-medium text-on-accent hover:bg-accent"
                >
                  Upload your first meeting
                </Link>
              </div>
            ) : (
              <MeetingsList meetings={data.recent} allowDelete={false} />
            )}
          </div>
        </>
      )}
    </section>
  )
}
