import { useQuery } from '@tanstack/react-query'
import { useEffect } from 'react'
import { useParams } from 'react-router'
import { NotSpecified, TaskStatusText } from '../../components/badges'
import { Spinner } from '../../components/Spinner'
import { getSharedNotes } from '../../lib/api'
import { duration, formatDate } from '../../lib/dates'

export const SHARED_DISCLAIMER =
  'MeetWise generates automated meeting notes and task suggestions. AI output may contain omissions or errors. Please review the transcript, decisions, owners and deadlines before relying on or sharing the notes.'
export const SHARED_UNAVAILABLE = 'This link has expired or was turned off. Ask the person who shared it for a new one.'

/** S-12 Shared notes (EXP-04): public, read-only, no audio or transcript; disclaimer always shown. */
export function SharedNotesPage() {
  const { token = '' } = useParams()
  const notes = useQuery({ queryKey: ['shared', token], queryFn: () => getSharedNotes(token), retry: false })
  useEffect(() => {
    const meta = document.createElement('meta')
    meta.name = 'robots'
    meta.content = 'noindex, nofollow'
    document.head.appendChild(meta)
    return () => meta.remove()
  }, [])
  return (
    <main className="mx-auto max-w-3xl space-y-4 p-6">
      <p className="text-small font-semibold text-accent">MeetWise · shared notes (read only)</p>
      {notes.isLoading && <Spinner label="Loading notes" />}
      {notes.error && <p className="text-text">{SHARED_UNAVAILABLE}</p>}
      {notes.data && (
        <article aria-labelledby="shared-title" className="space-y-5">
          <header>
            <h1 id="shared-title" className="text-title font-semibold break-words">
              {notes.data.title}
            </h1>
            <p className="text-small text-muted">
              {formatDate(notes.data.meeting_date)} · Duration {duration(notes.data.duration_seconds)} · Link expires{' '}
              {formatDate(notes.data.expires_at.slice(0, 10))}
            </p>
          </header>
          <p role="note" className="rounded-md border border-warning/40 bg-warning-bg p-3 text-small text-warning">
            <span aria-hidden="true">⚠ </span>
            {SHARED_DISCLAIMER}
          </p>
          <section aria-labelledby="s-ov">
            <h2 id="s-ov" className="text-heading font-semibold">Overview</h2>
            <p className="mt-1 text-small leading-6 whitespace-pre-line">{notes.data.overview}</p>
          </section>
          <section aria-labelledby="s-kp">
            <h2 id="s-kp" className="text-heading font-semibold">Key points</h2>
            {notes.data.key_points.map((t, i) => (
              <div key={i} className="mt-2">
                <h3 className="text-small font-semibold">{t.topic}</h3>
                <ul className="mt-1 list-disc pl-5 text-small">
                  {t.points.map((p, j) => (
                    <li key={j}>{p}</li>
                  ))}
                </ul>
              </div>
            ))}
          </section>
          <section aria-labelledby="s-dec">
            <h2 id="s-dec" className="text-heading font-semibold">Decisions</h2>
            <ol className="mt-1 list-decimal pl-5 text-small">
              {notes.data.decisions.map((d, i) => (
                <li key={i}>
                  {d.decision_text}
                  {!d.confirmed && <span className="text-muted"> (unconfirmed)</span>}
                </li>
              ))}
            </ol>
          </section>
          <section aria-labelledby="s-tasks">
            <h2 id="s-tasks" className="text-heading font-semibold">Action items</h2>
            <ul className="mt-1 space-y-2 text-small">
              {notes.data.action_items.map((t, i) => (
                <li key={i}>
                  <p className="font-medium">
                    {t.task_text}
                    {!t.confirmed && <span className="font-normal text-muted"> (unconfirmed)</span>}
                  </p>
                  <p className="text-text">
                    Owner: {t.owner ?? <NotSpecified />} · Due:{' '}
                    {t.due_date ? formatDate(t.due_date) : t.due_date_text ?? <NotSpecified />} ·{' '}
                    <TaskStatusText status={t.status} />
                  </p>
                </li>
              ))}
            </ul>
          </section>
          <section aria-labelledby="s-q">
            <h2 id="s-q" className="text-heading font-semibold">Open questions</h2>
            <ul className="mt-1 list-disc pl-5 text-small">
              {notes.data.open_questions.map((q, i) => (
                <li key={i}>{q}</li>
              ))}
            </ul>
          </section>
        </article>
      )}
    </main>
  )
}
