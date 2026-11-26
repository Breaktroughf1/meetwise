import { useQuery } from '@tanstack/react-query'
import type { LucideIcon } from 'lucide-react'
import { Clock, FileText, LayoutTemplate, ListChecks, Plus, RotateCw } from 'lucide-react'
import { Link, useSearchParams } from 'react-router'
import { Button, buttonClasses, cx, EmptyState, Icon, LoadingRegion, Notice, Page, PageHeader, SectionHeader, Skeleton } from '../components/ui'
import { MeetingsList } from '../features/meetings/MeetingsList'
import { GettingStarted } from '../features/onboarding/GettingStarted'
import { templateLabel } from '../features/templates/templateLabels'
import { getDashboard, listTemplates } from '../lib/api'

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
  const [params, setParams] = useSearchParams()
  const selectedTemplate = params.get('template') ?? ''

  const { data, isLoading, error, refetch, isRefetching } = useQuery({
    queryKey: ['dashboard', selectedTemplate],
    queryFn: () => getDashboard(selectedTemplate || undefined),
    // Live status for in-progress meetings (FSD S-03): refresh every 3 s while any is running.
    refetchInterval: (q) => (q.state.data?.recent.some((m) => RUNNING.has(m.status)) ? 3000 : false),
  })
  const templatesQuery = useQuery({ queryKey: ['templates'], queryFn: listTemplates, staleTime: 60_000 })
  const templates = templatesQuery.data?.items

  const setTemplateFilter = (slug: string) =>
    setParams(
      (prev) => {
        const next = new URLSearchParams(prev)
        if (slug) next.set('template', slug)
        else next.delete('template')
        return next
      },
      { replace: true },
    )

  // Build ordered template filter options from live counts + user templates
  const templateCounts = data?.by_template ?? {}
  const activeSlugs = Array.from(
    new Set([
      ...Object.keys(templateCounts).filter((k) => (templateCounts[k] ?? 0) > 0),
      ...(selectedTemplate ? [selectedTemplate] : []),
    ]),
  )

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
          {!selectedTemplate && data.recent.every((m) => m.is_sample) && <GettingStarted />}
          <div className="grid grid-cols-3 gap-2 sm:gap-3">
            <Stat label="Meetings" value={data.meetings} icon={FileText} to="/meetings" />
            <Stat label="Open tasks" value={data.open_tasks} icon={ListChecks} to="/tasks" />
            <Stat label="Overdue" value={data.overdue} icon={Clock} to="/tasks?due=overdue" alert={data.overdue > 0} />
          </div>
          <section aria-labelledby="recent-title" className="space-y-4">
            <SectionHeader
              id="recent-title"
              title={selectedTemplate ? `Recent · ${templateLabel(selectedTemplate, templates)}` : 'Recent meetings'}
              size="heading"
              actions={
                <div className="flex items-center gap-4">
                  <Link to="/templates" className="inline-flex min-h-11 items-center gap-1 text-small font-medium text-muted hover:text-text">
                    <Icon as={LayoutTemplate} size="sm" />
                    Templates
                  </Link>
                  {data.meetings > 0 && (
                    <Link
                      to={selectedTemplate ? `/meetings?template=${encodeURIComponent(selectedTemplate)}` : '/meetings'}
                      className="inline-flex min-h-11 items-center text-small font-medium text-accent hover:underline"
                    >
                      All meetings
                    </Link>
                  )}
                </div>
              }
            />
            {activeSlugs.length > 0 && (
              <div
                role="group"
                aria-label="Filter recent meetings by template"
                className="flex flex-wrap items-center gap-2"
              >
                <button
                  type="button"
                  aria-pressed={!selectedTemplate}
                  onClick={() => setTemplateFilter('')}
                  className={cx(
                    'inline-flex min-h-11 items-center gap-1.5 rounded-full border px-3 text-small font-medium transition-colors',
                    !selectedTemplate
                      ? 'border-accent bg-accent text-on-accent'
                      : 'border-border bg-surface text-muted hover:border-border-strong hover:text-text',
                  )}
                >
                  All
                  <span className="tabular-nums opacity-80">({data.meetings})</span>
                </button>
                {activeSlugs.map((slug) => {
                  const active = selectedTemplate === slug
                  const count = templateCounts[slug] ?? 0
                  return (
                    <button
                      key={slug}
                      type="button"
                      aria-pressed={active}
                      onClick={() => setTemplateFilter(active ? '' : slug)}
                      className={cx(
                        'inline-flex min-h-11 items-center gap-1.5 rounded-full border px-3 text-small font-medium transition-colors',
                        active
                          ? 'border-accent bg-accent text-on-accent'
                          : 'border-border bg-surface text-muted hover:border-border-strong hover:text-text',
                      )}
                    >
                      {templateLabel(slug, templates)}
                      <span className="tabular-nums opacity-80">({count})</span>
                    </button>
                  )
                })}
              </div>
            )}
            {data.recent.length === 0 ? (
              selectedTemplate ? (
                <EmptyState
                  icon={LayoutTemplate}
                  title={`No meetings using “${templateLabel(selectedTemplate, templates)}” yet.`}
                  action={
                    <Button variant="secondary" onClick={() => setTemplateFilter('')}>
                      Show all templates
                    </Button>
                  }
                >
                  Try another template filter or create a new meeting with this template.
                </EmptyState>
              ) : (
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
              )
            ) : (
              <MeetingsList meetings={data.recent} allowDelete={false} templates={templates} />
            )}
          </section>
        </>
      )}
    </Page>
  )
}
