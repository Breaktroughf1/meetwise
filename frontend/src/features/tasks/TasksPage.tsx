import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { NeedsReviewChip, NotSpecified } from '../../components/badges'
import { Spinner } from '../../components/Spinner'
import { Alert } from '../../components/ui'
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

  return (
    <section aria-labelledby="tasks-title" className="space-y-4">
      <h1 id="tasks-title" className="text-title font-semibold">
        My Tasks
      </h1>
      <div className="flex flex-wrap items-end gap-3">
        <div>
          <label htmlFor="task-status" className="block text-small font-medium">
            Status
          </label>
          <select id="task-status" value={status} onChange={(e) => setParam('status', e.target.value, 'open')} className="mt-1 rounded-md border border-border-strong bg-surface px-3 py-2 text-small">
            {STATUS_FILTERS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="task-due" className="block text-small font-medium">
            Due
          </label>
          <select id="task-due" value={due} onChange={(e) => setParam('due', e.target.value, 'all')} className="mt-1 rounded-md border border-border-strong bg-surface px-3 py-2 text-small">
            {DUE_FILTERS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </div>
        <div className="min-w-40 flex-1">
          <label htmlFor="task-owner" className="block text-small font-medium">
            Owner
          </label>
          <input id="task-owner" type="search" value={owner} maxLength={100} onChange={(e) => setOwner(e.target.value)} className="mt-1 block w-full rounded-md border border-border-strong bg-surface px-3 py-2 text-small" />
        </div>
      </div>

      {tasks.isLoading && <Spinner label="Loading tasks" />}
      {tasks.error && <Alert kind="error">{(tasks.error as Error).message}</Alert>}
      {change.error && <Alert kind="error">{(change.error as Error).message}</Alert>}
      {tasks.data && (
        <p className="text-small text-muted" role="status" aria-live="polite">
          {tasks.data.items.length} {tasks.data.items.length === 1 ? 'task' : 'tasks'}
        </p>
      )}
      {tasks.data && tasks.data.items.length === 0 && <p className="text-muted">No tasks match these filters.</p>}
      {tasks.data && tasks.data.items.length > 0 && (
        <div className="relative overflow-x-auto rounded-lg border border-border bg-surface">
          <table className="w-full min-w-[720px] text-left text-small">
            <thead className="border-b border-border text-caption uppercase tracking-wide text-muted">
              <tr>
                <th scope="col" className="px-4 py-2">Task</th>
                <th scope="col" className="px-4 py-2">Meeting</th>
                <th scope="col" className="px-4 py-2">Owner</th>
                <th scope="col" className="px-4 py-2">Due</th>
                <th scope="col" className="px-4 py-2">Status</th>
              </tr>
            </thead>
            <tbody>
              {tasks.data.items.map((t) => (
                <tr key={t.id} className="border-b border-border align-top">
                  <td className="px-4 py-2">
                    <span className="font-medium">{t.task_text}</span>
                    {t.needs_review && !t.confirmed && (
                      <span className="ml-2">
                        <NeedsReviewChip />
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-2">
                    <Link to={`/meetings/${t.meeting_id}`} className="text-accent underline">
                      {t.meeting_title}
                    </Link>
                  </td>
                  <td className="px-4 py-2">{t.owner ?? <NotSpecified />}</td>
                  <td className="px-4 py-2">
                    <DueCell item={t} />
                  </td>
                  <td className="px-4 py-2">
                    <select
                      aria-label={`Status of ${t.task_text}`}
                      value={t.status}
                      disabled={change.isPending}
                      onChange={(e) => change.mutate({ meetingId: t.meeting_id, id: t.id, status: e.target.value as TaskStatus })}
                      className="rounded-md border border-border-strong bg-surface px-2 py-1 text-small"
                    >
                      {STATUSES.map((s) => (
                        <option key={s.value} value={s.value}>
                          {s.label}
                        </option>
                      ))}
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
