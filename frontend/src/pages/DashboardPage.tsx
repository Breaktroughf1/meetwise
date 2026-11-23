import { useQuery } from '@tanstack/react-query'
import type { LucideIcon } from 'lucide-react'
import { Clock, FileText, ListChecks, Plus, RotateCw } from 'lucide-react'
import { Link } from 'react-router'
import { Button, buttonClasses, cx, EmptyState, Icon, LoadingRegion, Notice, Page, PageHeader, SectionHeader, Skeleton } from '../components/ui'
import { MeetingsList } from '../features/meetings/MeetingsList'
import { GettingStarted } from '../features/onboarding/GettingStarted'
import { getDashboard } from '../lib/api'

const RUNNING = new Set(['uploaded', 'transcribing', 'analyzing'])

function Stat({ label, value, icon, to, alert }: { label: string; value: number; icon: LucideIcon; to: string; alert?: boolean }) {
  return (
    <Link
      to={to}
      className={cx(
        'group rounded-lg bg-surface p-3 shadow-1 transition-transform duration-(--mw-duration-press) ease-press active:scale-(--mw-scale-press) sm:p-4',
        'hover:shadow-2',
      )}
    >
      <span className={cx('flex items-center gap-1.5 text-caption font-medium sm:text-small', alert ? 'text-danger' : 'text-muted')}>
        <Icon as={icon} size="sm" />
        {label}
      </span>
      <span className="mt-1 block text-title font-semibold tabular-nums sm:text-display">{value}</span>
    </Link>
  )
}

function DashboardSkeleton() {
  return (
    <LoadingRegion label="Loading dashboard" className="space-y-8">
      <div className="grid grid-cols-3 gap-3">
        {[0, 1, 2].map((i) => (
          <div key={i} className="rounded-lg bg-surface p-4 shadow-1">
            <Skeleton className="h-4 w-20" />
            <Skeleton className="mt-3 h-8 w-10" />
          </div>
        ))}
      </div>
      <div className="space-y-3">
        <Skeleton className="h-6 w-40" />
        {[0, 1].map((i) => (
          <div key={i} className="rounded-lg bg-surface p-4 shadow-1">
            <Skeleton className="h-4 w-2/3" />
            <Skeleton className="mt-2 h-3 w-1/3" />
          </div>
        ))}
      </div>
    </LoadingRegion>
  )
}

export function DashboardPage() {
  const { data, isLoading, error, refetch, isRefetching } = useQuery({
    queryKey: ['dashboard'],
    queryFn: getDashboard,
    // Live status for in-progress meetings (FSD S-03): refresh every 3 s while any is running.
    refetchInterval: (q) => (q.state.data?.recent.some((m) => RUNNING.has(m.status)) ? 3000 : false),
  })

  return (
    <Page labelledBy="dash-title">
      <PageHeader id="dash-title" title="Dashboard" />
      {isLoading && <DashboardSkeleton />}
      {error && (
        <Notice
          tone="danger"
          title="The dashboard couldn’t load."
          action={
            <Button size="sm" variant="secondary" icon={RotateCw} loading={isRefetching} onClick={() => void refetch()}>
              Try again
            </Button>
          }
        >
          {(error as Error).message}
        </Notice>
      )}
      {data && (
        <>
          {data.recent.every((m) => m.is_sample) && <GettingStarted />}
          <div className="grid grid-cols-3 gap-2 sm:gap-3">
            <Stat label="Meetings" value={data.meetings} icon={FileText} to="/meetings" />
            <Stat label="Open tasks" value={data.open_tasks} icon={ListChecks} to="/tasks" />
            <Stat label="Overdue" value={data.overdue} icon={Clock} to="/tasks?due=overdue" alert={data.overdue > 0} />
          </div>
          <section aria-labelledby="recent-title" className="space-y-4">
            <SectionHeader
              id="recent-title"
              title="Recent meetings"
              size="heading"
              actions={
                data.recent.length > 0 && (
                  <Link to="/meetings" className="inline-flex min-h-11 items-center text-small font-medium text-accent hover:underline">
                    All meetings
                  </Link>
                )
              }
            />
            {data.recent.length === 0 ? (
              <EmptyState
                icon={FileText}
                title="No meetings yet."
                action={
                  <Link to="/meetings/new" className={buttonClasses('primary')}>
                    <Icon as={Plus} />
                    Upload your first meeting
                  </Link>
                }
              >
                Upload a recording or transcript, paste text, or record in the browser.
              </EmptyState>
            ) : (
              <MeetingsList meetings={data.recent} allowDelete={false} />
            )}
          </section>
        </>
      )}
    </Page>
  )
}
