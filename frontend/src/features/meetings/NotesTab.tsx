import type { ReactNode } from 'react'
import { NeedsReviewChip, NotSpecified, TaskStatusText } from '../../components/badges'
import { formatDate } from '../../lib/dates'
import type { MeetingDetail } from '../../lib/types'
import { Evidence } from './Evidence'
import {
  AddDecision,
  DecisionEditControls,
  KeyPointsEditor,
  OpenQuestionsEditor,
  OverviewEditor,
} from './NotesEditors'

/** Document-style section (direction A): separated by space and a hairline, not a box. Edit
 * controls from the editors sit in the heading row (they position against the inner wrapper). */
function Section({ title, count, children }: { title: string; count?: number; children: ReactNode }) {
  const id = `sec-${title.toLowerCase().replace(/\s+/g, '-')}`
  return (
    <section aria-labelledby={id} className="py-8 first:pt-0">
      <div className="relative">
        <div className="flex items-baseline gap-2 pr-28 sm:pr-56">
          <h2 id={id} className="text-title font-semibold">
            {title}
          </h2>
          {count !== undefined && count > 0 && (
            <span className="text-title text-muted tabular-nums">
              {count}
              <span className="sr-only"> items</span>
            </span>
          )}
        </div>
        <div className="mt-4">{children}</div>
      </div>
    </section>
  )
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="text-small text-muted italic">{children}</p>
}

export function NotesTab({
  meeting,
  onOpenEvidence,
  onSeekMedia,
  decisionActions,
  actionItems,
  editable = false,
}: {
  meeting: MeetingDetail
  editable?: boolean
  onOpenEvidence: (idx: number) => void
  onSeekMedia?: (ms: number) => void
  decisionActions?: (decisionId: string) => ReactNode
  actionItems?: ReactNode
}) {
  const a = meeting.analysis
  if (!a) return <Empty>No notes yet.</Empty>
  const keyPoints =
    a.key_points.length === 0 ? (
      <Empty>No key points.</Empty>
    ) : (
      <div className="space-y-3">
        {a.key_points.map((t, i) => (
          <div key={i}>
            <h3 className="text-small font-semibold">{t.topic}</h3>
            <ul className="mt-1.5 list-disc space-y-1.5 pl-5 marker:text-muted">
              {t.points.map((p, j) => (
                <li key={j}>{p}</li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    )
  const openQuestions =
    a.open_questions.length === 0 ? (
      <Empty>No open questions.</Empty>
    ) : (
      <ul className="list-disc space-y-1.5 pl-5 marker:text-muted">
        {a.open_questions.map((q, i) => (
          <li key={i}>{q}</li>
        ))}
      </ul>
    )
  return (
    <div className="divide-y divide-border">
      <Section title="Overview">
        {editable ? (
          <OverviewEditor meeting={meeting} />
        ) : (
          <p className="max-w-[68ch] text-body whitespace-pre-line">{a.overview}</p>
        )}
      </Section>

      <Section title="Key points">
        {editable ? <KeyPointsEditor meeting={meeting} view={keyPoints} /> : keyPoints}
      </Section>

      <Section title="Decisions" count={meeting.decisions.length}>
        {meeting.decisions.length === 0 ? (
          <Empty>No decisions recorded.</Empty>
        ) : (
          <ol className="divide-y divide-border">
            {meeting.decisions.map((d) => (
              <li key={d.id} className="flex flex-col gap-3 py-4 first:pt-0 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0">
                  <p className="font-medium [overflow-wrap:anywhere]">{d.decision_text}</p>
                  {d.needs_review && !d.confirmed && (
                    <div className="mt-1.5">
                      <NeedsReviewChip />
                    </div>
                  )}
                  <Evidence
                    quote={d.evidence}
                    segmentIdx={d.segment_idx}
                    startMs={d.start_ms}
                    onOpen={onOpenEvidence}
                    onSeek={onSeekMedia}
                    needsReview={d.needs_review && !d.confirmed}
                  />
                </div>
                <div className="flex shrink-0 items-center gap-1 sm:flex-col sm:items-end">
                  {decisionActions?.(d.id)}
                  {editable && <DecisionEditControls meetingId={meeting.id} decision={d} />}
                </div>
              </li>
            ))}
          </ol>
        )}
        {editable && <AddDecision meetingId={meeting.id} />}
      </Section>

      <Section title="Action items" count={meeting.action_items.length}>
        {actionItems ??
          (meeting.action_items.length === 0 ? (
            <Empty>No action items.</Empty>
          ) : (
            <ul className="space-y-3">
              {meeting.action_items.map((t) => (
                <li key={t.id} className="text-small">
                  <p className="font-medium">{t.task_text}</p>
                  <p className="text-text">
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
        {editable ? <OpenQuestionsEditor meeting={meeting} view={openQuestions} /> : openQuestions}
      </Section>
    </div>
  )
}
