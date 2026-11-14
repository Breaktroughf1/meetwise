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
      <p className="text-sm font-semibold text-indigo-700">MeetWise · shared notes (read only)</p>
      {notes.isLoading && <Spinner label="Loading notes" />}
      {notes.error && <p className="text-slate-700">{SHARED_UNAVAILABLE}</p>}
      {notes.data && (
        <article aria-labelledby="shared-title" className="space-y-5">
          <header>
            <h1 id="shared-title" className="text-2xl font-semibold break-words">
              {notes.data.title}
            </h1>
            <p className="text-sm text-slate-600">
              {formatDate(notes.data.meeting_date)} · Duration {duration(notes.data.duration_seconds)} · Link expires{' '}
              {formatDate(notes.data.expires_at.slice(0, 10))}
            </p>
          </header>
          <p role="note" className="rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
            <span aria-hidden="true">⚠ </span>
            {SHARED_DISCLAIMER}
          </p>
          <section aria-labelledby="s-ov">
            <h2 id="s-ov" className="text-lg font-semibold">Overview</h2>
            <p className="mt-1 text-sm leading-6 whitespace-pre-line">{notes.data.overview}</p>
          </section>
          <section aria-labelledby="s-kp">
            <h2 id="s-kp" className="text-lg font-semibold">Key points</h2>
            {notes.data.key_points.map((t, i) => (
              <div key={i} className="mt-2">
                <h3 className="text-sm font-semibold">{t.topic}</h3>
                <ul className="mt-1 list-disc pl-5 text-sm">
                  {t.points.map((p, j) => (
                    <li key={j}>{p}</li>
                  ))}
                </ul>
              </div>
            ))}
          </section>
          <section aria-labelledby="s-dec">
            <h2 id="s-dec" className="text-lg font-semibold">Decisions</h2>
            <ol className="mt-1 list-decimal pl-5 text-sm">
              {notes.data.decisions.map((d, i) => (
                <li key={i}>
                  {d.decision_text}
                  {!d.confirmed && <span className="text-slate-500"> (unconfirmed)</span>}
                </li>
              ))}
            </ol>
          </section>
          <section aria-labelledby="s-tasks">
            <h2 id="s-tasks" className="text-lg font-semibold">Action items</h2>
            <ul className="mt-1 space-y-2 text-sm">
              {notes.data.action_items.map((t, i) => (
                <li key={i}>
                  <p className="font-medium">
                    {t.task_text}
                    {!t.confirmed && <span className="font-normal text-slate-500"> (unconfirmed)</span>}
                  </p>
                  <p className="text-slate-700">
                    Owner: {t.owner ?? <NotSpecified />} · Due:{' '}
                    {t.due_date ? formatDate(t.due_date) : t.due_date_text ?? <NotSpecified />} ·{' '}
                    <TaskStatusText status={t.status} />
                  </p>
                </li>
              ))}
            </ul>
          </section>
          <section aria-labelledby="s-q">
            <h2 id="s-q" className="text-lg font-semibold">Open questions</h2>
            <ul className="mt-1 list-disc pl-5 text-sm">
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
