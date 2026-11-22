import { ChevronDown, FileText, ListChecks, X } from 'lucide-react'
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { NeedsReviewChip, NotSpecified } from '../../components/badges'
import { Alert, Button, controlClasses, cx, EmptyState, Icon, LoadingRegion, Page, PageHeader, SelectField, Skeleton, TextField } from '../../components/ui'
import { listTasks, updateActionItem } from '../../lib/api'
import type { TaskStatus } from '../../lib/types'
import { useDebounced } from '../../lib/useDebounced'
import { DueCell } from '../meetings/ActionItemsSection'

const STATUS_FILTERS = [
  { value: 'open', label: 'Not completed' },
  { value: 'pending', label: 'Pending' },
  { value: 'in_progress', label: 'In progress' },
  { value: 'completed', label: 'Completed' },
  { value: 'all', label: 'All' },
]
const DUE_FILTERS = [
  { value: 'all', label: 'Any date' },
  { value: 'overdue', label: 'Overdue' },
  { value: 'week', label: 'Next 7 days' },
  { value: 'none', label: 'No date' },
]
const STATUSES: { value: TaskStatus; label: string }[] = [
  { value: 'pending', label: 'Pending' },
  { value: 'in_progress', label: 'In progress' },
  { value: 'completed', label: 'Completed' },
]

/** S-08 My Tasks (TSK-02, T-17): tasks across all meetings with filters and inline status. */
export function TasksPage() {
  const queryClient = useQueryClient()
  const [params, setParams] = useSearchParams()
  const status = params.get('status') ?? 'open'
  const due = params.get('due') ?? 'all'
  const [owner, setOwner] = useState(params.get('owner') ?? '')
  const debouncedOwner = useDebounced(owner.trim())

  const setParam = (key: string, value: string, fallback: string) =>
    setParams(
      (prev) => {
        const next = new URLSearchParams(prev)
        if (value && value !== fallback) next.set(key, value)
        else next.delete(key)
        return next
      },
      { replace: true },
    )
  useEffect(() => setParam('owner', debouncedOwner, ''), [debouncedOwner]) // eslint-disable-line react-hooks/exhaustive-deps

  const filters = { status, due, owner: debouncedOwner || undefined }
  const tasks = useQuery({
    queryKey: ['tasks', filters],
    queryFn: () => listTasks(filters),
    placeholderData: keepPreviousData,
  })
  const change = useMutation({
    mutationFn: (v: { meetingId: string; id: string; status: TaskStatus }) =>
      updateActionItem(v.meetingId, v.id, { status: v.status }),
    onSuccess: (_d, v) => {
      void queryClient.invalidateQueries({ queryKey: ['tasks'] })
      void queryClient.invalidateQueries({ queryKey: ['dashboard'] })
      void queryClient.invalidateQueries({ queryKey: ['meeting', v.meetingId] })
    },
  })

  const clearFilters = () => {
    setOwner('')
    setParams(new URLSearchParams(), { replace: true })
  }
  const filtered = status !== 'open' || due !== 'all' || Boolean(debouncedOwner)

  return (
    <Page labelledBy="tasks-title">
      <PageHeader id="tasks-title" title="My Tasks" description="Action items from your meetings and the ones linked to you in workspaces." />
      <div className="grid gap-3 sm:grid-cols-[12rem_12rem_minmax(0,1fr)] sm:items-end">
        <SelectField id="task-status" label="Status" value={status} onChange={(e) => setParam('status', e.target.value, 'open')}>
          {STATUS_FILTERS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </SelectField>
        <SelectField id="task-due" label="Due" value={due} onChange={(e) => setParam('due', e.target.value, 'all')}>
          {DUE_FILTERS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </SelectField>
        <TextField id="task-owner" type="search" label="Owner" placeholder="Any owner" value={owner} maxLength={100} onChange={(e) => setOwner(e.target.value)} />
      </div>

      {tasks.isLoading && (
        <LoadingRegion label="Loading tasks" className="space-y-px overflow-hidden rounded-lg bg-surface shadow-1">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="p-4">
              <Skeleton className="h-4 w-2/3" />
              <Skeleton className="mt-2 h-3 w-1/2" />
            </div>
          ))}
        </LoadingRegion>
      )}
      {tasks.error && <Alert kind="error">{(tasks.error as Error).message}</Alert>}
      {change.error && <Alert kind="error">{(change.error as Error).message}</Alert>}
      {tasks.data && (
        <div className="flex items-center justify-between gap-3">
          <p className="text-small text-muted" role="status" aria-live="polite">
            {tasks.data.items.length} {tasks.data.items.length === 1 ? 'task' : 'tasks'}
          </p>
          {filtered && (
            <Button variant="ghost" size="sm" icon={X} onClick={clearFilters}>
              Clear filters
            </Button>
          )}
        </div>
      )}
      {tasks.data && tasks.data.items.length === 0 && (
        <EmptyState icon={ListChecks} title="No tasks match these filters.">
          {filtered ? 'Try another status or due date, or clear the filters.' : 'Action items from your meetings appear here.'}
        </EmptyState>
      )}
      {tasks.data && tasks.data.items.length > 0 && (
        <ul className="divide-y divide-border overflow-hidden rounded-lg bg-surface shadow-1">
          {tasks.data.items.map((t) => (
            <li key={t.id} className="flex flex-col gap-3 px-4 py-4 sm:flex-row sm:items-start sm:justify-between sm:px-5">
              <div className="min-w-0 flex-1">
                <p className="font-medium [overflow-wrap:anywhere]">{t.task_text}</p>
                <dl className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-small">
                  <div className="flex min-w-0 items-center gap-1.5">
                    <dt className="sr-only">Meeting</dt>
                    <dd className="min-w-0">
                      <Link to={`/meetings/${t.meeting_id}`} className="inline-flex max-w-full items-center gap-1 font-medium text-accent hover:underline">
                        <Icon as={FileText} size="sm" />
                        <span className="truncate" title={t.meeting_title}>
                          {t.meeting_title}
                        </span>
                      </Link>
                    </dd>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <dt className="text-muted">Owner</dt>
                    <dd>{t.owner ?? <NotSpecified />}</dd>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <dt className="text-muted">Due</dt>
                    <dd>
                      <DueCell item={t} />
                    </dd>
                  </div>
                  {t.needs_review && !t.confirmed && (
                    <div>
                      <dt className="sr-only">Review</dt>
                      <dd>
                        <NeedsReviewChip />
                      </dd>
                    </div>
                  )}
                </dl>
              </div>
              <div className="relative w-full shrink-0 sm:w-40">
                <select
                  aria-label={`Status of ${t.task_text}`}
                  value={t.status}
                  disabled={change.isPending}
                  onChange={(e) => change.mutate({ meetingId: t.meeting_id, id: t.id, status: e.target.value as TaskStatus })}
                  className={cx(controlClasses, 'appearance-none pr-10 text-small')}
                >
                  {STATUSES.map((st) => (
                    <option key={st.value} value={st.value}>
                      {st.label}
                    </option>
                  ))}
                </select>
                <Icon as={ChevronDown} className="pointer-events-none absolute top-1/2 right-3 -translate-y-1/2 text-muted" />
              </div>
            </li>
          ))}
        </ul>
      )}
    </Page>
  )
}
