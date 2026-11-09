import type { ReactNode } from 'react'
import { NeedsReviewChip, NotSpecified, TaskStatusText } from '../../components/badges'
import { formatDate } from '../../lib/dates'
import type { MeetingDetail } from '../../lib/types'
import { Evidence } from './Evidence'

function Section({ title, children }: { title: string; children: ReactNode }) {
  const id = `sec-${title.toLowerCase().replace(/\s+/g, '-')}`
  return (
    <section aria-labelledby={id} className="rounded-xl border border-slate-200 bg-white p-5">
      <h2 id={id} className="text-lg font-semibold">
        {title}
      </h2>
      <div className="mt-3">{children}</div>
    </section>
  )
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="text-sm text-slate-500">{children}</p>
}

export function NotesTab({
  meeting,
  onOpenEvidence,
  decisionActions,
  actionItems,
}: {
  meeting: MeetingDetail
  onOpenEvidence: (idx: number) => void
  decisionActions?: (decisionId: string) => ReactNode
  actionItems?: ReactNode
}) {
  const a = meeting.analysis
  if (!a) return <Empty>No notes yet.</Empty>
  return (
    <div className="space-y-4">
      <Section title="Overview">
        <p className="text-sm leading-6 whitespace-pre-line">{a.overview}</p>
      </Section>

      <Section title="Key points">
        {a.key_points.length === 0 ? (
          <Empty>No key points.</Empty>
        ) : (
          <div className="space-y-3">
            {a.key_points.map((t, i) => (
              <div key={i}>
                <h3 className="text-sm font-semibold">{t.topic}</h3>
                <ul className="mt-1 list-disc space-y-1 pl-5 text-sm">
                  {t.points.map((p, j) => (
                    <li key={j}>{p}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        )}
      </Section>

      <Section title="Decisions">
        {meeting.decisions.length === 0 ? (
          <Empty>No decisions recorded.</Empty>
        ) : (
          <ol className="space-y-4">
            {meeting.decisions.map((d) => (
              <li key={d.id} className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                <div>
                  <p className="text-sm font-medium">{d.decision_text}</p>
                  <Evidence quote={d.evidence} segmentIdx={d.segment_idx} startMs={d.start_ms} onOpen={onOpenEvidence} />
                  {d.needs_review && !d.confirmed && (
                    <div className="mt-1">
                      <NeedsReviewChip />
                    </div>
                  )}
                </div>
                {decisionActions?.(d.id)}
              </li>
            ))}
          </ol>
        )}
      </Section>

      <Section title="Action items">
        {actionItems ??
          (meeting.action_items.length === 0 ? (
            <Empty>No action items.</Empty>
          ) : (
            <ul className="space-y-3">
              {meeting.action_items.map((t) => (
                <li key={t.id} className="text-sm">
                  <p className="font-medium">{t.task_text}</p>
                  <p className="text-slate-700">
                    Owner: {t.owner ?? <NotSpecified />} · Due:{' '}
                    {t.due_date ? formatDate(t.due_date) : t.due_date_text ?? <NotSpecified />} ·{' '}
                    <TaskStatusText status={t.status} />
                  </p>
                  {t.needs_review && <NeedsReviewChip />}
                </li>
              ))}
            </ul>
          ))}
      </Section>

      <Section title="Open questions">
        {a.open_questions.length === 0 ? (
          <Empty>No open questions.</Empty>
        ) : (
          <ul className="list-disc space-y-1 pl-5 text-sm">
            {a.open_questions.map((q, i) => (
              <li key={i}>{q}</li>
            ))}
          </ul>
        )}
      </Section>
    </div>
  )
}
