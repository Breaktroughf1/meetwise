import { useState } from 'react'
import { Link } from 'react-router'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { StatusBadge } from '../../components/badges'
import { Alert, Button } from '../../components/ui'
import { duration, formatDate } from '../../lib/dates'
import type { MeetingSummary } from '../../lib/types'
import { DELETE_BODY, useDeleteMeeting } from './useDeleteMeeting'

export function MeetingsList({ meetings, allowDelete = true }: { meetings: MeetingSummary[]; allowDelete?: boolean }) {
  const [pending, setPending] = useState<MeetingSummary | null>(null)
  const remove = useDeleteMeeting(() => setPending(null))
  return (
    <>
      {remove.error && <Alert kind="error">{(remove.error as Error).message}</Alert>}
      <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
        {meetings.map((m) => (
          <li key={m.id} className="flex flex-col gap-2 p-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="min-w-0">
              <Link to={`/meetings/${m.id}`} className="font-medium text-slate-900 hover:underline">
                {m.title}
              </Link>
              <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-slate-600">
                <span>{formatDate(m.meeting_date)}</span>
                <span>Duration {duration(m.duration_seconds)}</span>
                <span>
                  {m.open_tasks} open {m.open_tasks === 1 ? 'task' : 'tasks'}
                </span>
                <StatusBadge status={m.status} />
              </p>
            </div>
            {allowDelete && (
              <Button variant="ghost" onClick={() => setPending(m)} aria-label={`Delete ${m.title}`}>
                Delete
              </Button>
            )}
          </li>
        ))}
      </ul>
      {pending && (
        <ConfirmDialog
          title={`Delete “${pending.title}”?`}
          body={DELETE_BODY}
          confirmLabel="Delete meeting"
          busy={remove.isPending}
          onConfirm={() => remove.mutate(pending.id)}
          onCancel={() => setPending(null)}
        />
      )}
    </>
  )
}
