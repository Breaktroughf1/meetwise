import { taskStatusLabel } from '../../components/badges'
import { duration, mmss } from '../../lib/dates'
import type { MeetingDetail } from '../../lib/types'

// Same text as the Markdown export footer (FSD §6, BR-20).
export const DISCLAIMER =
  'MeetWise generates automated meeting notes and task suggestions. AI output may contain omissions or errors. Please review the transcript, decisions, owners and deadlines before relying on or sharing the notes.'

/** Print-only layout used for "Print / Save as PDF" (browser print, ADR-009). */
export function PrintableNotes({ meeting: m }: { meeting: MeetingDetail }) {
  const a = m.analysis
  if (!a) return null
  const unconfirmed = ' (unconfirmed)'
  return (
    <div aria-hidden="true" className="print-area hidden text-[11pt] leading-snug text-text print:block">
      <h1 className="text-title font-bold">{m.title}</h1>
      <p className="mt-1">
        <strong>Date:</strong> {m.meeting_date} · <strong>Duration:</strong> {duration(m.duration_seconds)} ·{' '}
        <strong>Participants:</strong> {m.participants.join(', ') || 'Not listed'}
      </p>
      <h2 className="mt-4 text-heading font-bold">Overview</h2>
      <p>{a.overview}</p>
      <h2 className="mt-4 text-heading font-bold">Key points</h2>
      {a.key_points.map((t, i) => (
        <div key={i} className="mt-2 break-inside-avoid">
          <h3 className="font-semibold">{t.topic}</h3>
          <ul className="list-disc pl-5">
            {t.points.map((p, j) => (
              <li key={j}>{p}</li>
            ))}
          </ul>
        </div>
      ))}
      <h2 className="mt-4 text-heading font-bold">Decisions</h2>
      <ol className="list-decimal pl-5">
        {m.decisions.map((d) => (
          <li key={d.id} className="break-inside-avoid">
            {d.decision_text}
            {!d.confirmed && unconfirmed}
            {d.evidence && <em> — “{d.evidence}”</em>}
            {d.start_ms !== null && ` (${mmss(d.start_ms)})`}
          </li>
        ))}
      </ol>
      <h2 className="mt-4 text-heading font-bold">Action items</h2>
      <table className="mt-1 w-full border-collapse text-left">
        <thead>
          <tr>
            {['Task', 'Owner', 'Due', 'Status'].map((h) => (
              <th key={h} className="border border-border-strong px-2 py-1">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {m.action_items.map((t) => (
            <tr key={t.id} className="break-inside-avoid">
              <td className="border border-border-strong px-2 py-1">
                {t.task_text}
                {!t.confirmed && unconfirmed}
              </td>
              <td className="border border-border-strong px-2 py-1">{t.owner ?? 'Not specified'}</td>
              <td className="border border-border-strong px-2 py-1">{t.due_date ?? t.due_date_text ?? 'Not specified'}</td>
              <td className="border border-border-strong px-2 py-1">{taskStatusLabel(t.status)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <h2 className="mt-4 text-heading font-bold">Open questions</h2>
      <ul className="list-disc pl-5">
        {a.open_questions.map((q, i) => (
          <li key={i}>{q}</li>
        ))}
      </ul>
      <hr className="my-4 border-border-strong" />
      <p className="text-[9pt] italic">{DISCLAIMER}</p>
    </div>
  )
}
