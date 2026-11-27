import { CalendarDays, Clock, LayoutTemplate, ListChecks, Trash } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { StatusBadge } from '../../components/badges'
import { Alert, Chip, Icon, IconButton } from '../../components/ui'
import { duration, formatDate } from '../../lib/dates'
import type { MeetingSummary, MeetingTemplate } from '../../lib/types'
import { templateLabel } from '../templates/templateLabels'
import { DELETE_BODY, useDeleteMeeting } from './useDeleteMeeting'

/** HIS-03 snippet: hits arrive wrapped in ⟦ ⟧ and are shown as <mark>; all text stays plain. */
export function Snippet({ text }: { text: string }) {
  const parts = text.split(/(⟦[^⟧]*⟧)/)
  return (
    <p className="mt-2 border-l-2 border-evidence pl-3 text-small text-text">
      <span className="sr-only">Match: </span>
      {parts.map((part, i) =>
        part.startsWith('⟦') && part.endsWith('⟧') ? (
          <mark key={i} className="rounded-sm bg-evidence/15 px-0.5 font-medium text-text">
            {part.slice(1, -1)}
          </mark>
        ) : (
          <span key={i}>{part.replace(/[⟦⟧]/g, '')}</span>
        ),
      )}
    </p>
  )
}

/** Meeting rows: the title is the link (whole row is a generous target); delete is a separate control. */
export function MeetingsList({
  meetings,
  allowDelete = true,
  templates,
}: {
  meetings: MeetingSummary[]
  allowDelete?: boolean
  templates?: MeetingTemplate[]
}) {
  const [pending, setPending] = useState<MeetingSummary | null>(null)
  const remove = useDeleteMeeting(() => setPending(null))
  return (
    <>
      {remove.error && <Alert kind="error">{(remove.error as Error).message}</Alert>}
      <ul className="divide-y divide-border overflow-hidden rounded-lg bg-surface shadow-1">
        {meetings.map((m) => (
          <li key={m.id} className="relative flex items-start gap-3 px-4 py-3.5 transition-colors hover:bg-sunken/60 sm:px-5">
            <div className="min-w-0 flex-1">
              <Link
                to={`/meetings/${m.id}`}
                className="font-medium text-text [overflow-wrap:anywhere] after:absolute after:inset-0 after:content-[''] hover:underline"
              >
                {m.title}
              </Link>
              <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-small text-muted">
                <span className="inline-flex items-center gap-1 tabular-nums">
                  <Icon as={CalendarDays} size="sm" />
                  {formatDate(m.meeting_date)}
                </span>
                {m.duration_seconds ? (
                  <span className="inline-flex items-center gap-1 tabular-nums">
                    <Icon as={Clock} size="sm" />
                    {duration(m.duration_seconds)}
                  </span>
                ) : null}
                <span className="inline-flex items-center gap-1">
                  <Icon as={ListChecks} size="sm" />
                  {m.open_tasks} open {m.open_tasks === 1 ? 'task' : 'tasks'}
                </span>
                {m.template && (
                  <Chip tone={m.template === 'general' ? 'neutral' : 'accent'} icon={LayoutTemplate}>
                    {templateLabel(m.template, templates)}
                  </Chip>
                )}
                <StatusBadge status={m.status} />
              </p>
              {m.snippet && <Snippet text={m.snippet} />}
            </div>
            {allowDelete && (
              <IconButton
                label={`Delete ${m.title}`}
                icon={Trash}
                variant="ghost"
                onClick={() => setPending(m)}
                className="relative z-[1] -my-1.5 -mr-2 text-muted hover:text-danger"
              />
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
