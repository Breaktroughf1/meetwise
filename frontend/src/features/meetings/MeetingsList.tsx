import { useState } from 'react'
import { Link } from 'react-router'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { StatusBadge } from '../../components/badges'
import { Alert, Button } from '../../components/ui'
import { duration, formatDate } from '../../lib/dates'
import type { MeetingSummary } from '../../lib/types'
import { DELETE_BODY, useDeleteMeeting } from './useDeleteMeeting'

/** HIS-03 snippet: hits arrive wrapped in ⟦ ⟧ and are shown as <mark>; all text stays plain. */
export function Snippet({ text }: { text: string }) {
  const parts = text.split(/(\u27e6[^\u27e7]*\u27e7)/)
  return (
    <p className="mt-1 text-sm text-slate-700">
      <span className="sr-only">Match: </span>
      {parts.map((part, i) =>
        part.startsWith('\u27e6') && part.endsWith('\u27e7') ? (
          <mark key={i} className="rounded bg-yellow-200 px-0.5">
            {part.slice(1, -1)}
          </mark>
        ) : (
          <span key={i}>{part.replace(/[\u27e6\u27e7]/g, '')}</span>
        ),
      )}
    </p>
  )
}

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
              {m.snippet && <Snippet text={m.snippet} />}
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
