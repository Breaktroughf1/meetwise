import { MessageCircleQuestionMark, Search } from 'lucide-react'
import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { Alert, Button, Notice, Page, PageHeader, Receipt, TextField } from '../../components/ui'
import { askMeetings, semanticSearch, type SearchHit } from '../../lib/api'
import { formatDate, mmss } from '../../lib/dates'

export const NOT_FOUND_ANSWER = "I couldn't find this in your meetings."

function HitList({ hits, label }: { hits: SearchHit[]; label: string }) {
  return (
    <ul aria-label={label} className="mt-2 divide-y divide-border">
      {hits.map((h) => (
        <li key={`${h.meeting_id}-${h.segment_idx}`} className="py-3 text-small first:pt-1">
          <p className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
            <Link to={`/meetings/${h.meeting_id}`} className="font-medium text-accent hover:underline">
              {h.title}
            </Link>
            <span className="text-muted tabular-nums">
              {formatDate(h.meeting_date)} · {mmss(h.start_ms)}
            </span>
          </p>
          <Receipt quote={h.text} source={h.speaker ?? undefined} className="mt-1.5" />
        </li>
      ))}
    </ul>
  )
}

/** S-13 Ask (SRCH-01, SRCH-02): questions answered only from your meetings, with sources; and
 * moments found by meaning. */
export function AskPage() {
  const [question, setQuestion] = useState('')
  const [q, setQ] = useState('')
  const ask = useMutation({ mutationFn: () => askMeetings(question.trim()) })
  const search = useMutation({ mutationFn: () => semanticSearch(q.trim()) })
  return (
    <Page width="reading" labelledBy="ask-title" className="space-y-6">
      <PageHeader id="ask-title" title="Ask your meetings" />
      <section aria-labelledby="question-title" className="rounded-lg bg-surface p-5 shadow-1 sm:p-6">
        <h2 id="question-title" className="text-heading font-semibold">
          Ask a question
        </h2>
        <Notice quiet className="mt-2">
          Answers use only your meetings and show where they come from. AI answers can be wrong: check the sources.
        </Notice>
        <form
          className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-end"
          onSubmit={(e) => {
            e.preventDefault()
            if (question.trim().length >= 3) ask.mutate()
          }}
        >
          <TextField className="flex-1" label="Question" placeholder="What did we decide about the database?" value={question} maxLength={300} onChange={(e) => setQuestion(e.target.value)} />
          <Button type="submit" icon={ask.isPending ? undefined : MessageCircleQuestionMark} disabled={question.trim().length < 3} loading={ask.isPending}>
            {ask.isPending ? 'Thinking…' : 'Ask'}
          </Button>
        </form>
        <div aria-live="polite">
          {ask.data &&
            (ask.data.found ? (
              <div className="mt-5 border-t border-border pt-4">
                <p className="max-w-[68ch] whitespace-pre-line">{ask.data.answer}</p>
                <h3 className="mt-4 text-small font-semibold">Sources</h3>
                <HitList hits={ask.data.citations} label="Sources" />
              </div>
            ) : (
              <p className="mt-5 border-t border-border pt-4 text-small text-muted">{NOT_FOUND_ANSWER}</p>
            ))}
        </div>
        {ask.error && <Alert kind="error">{(ask.error as Error).message}</Alert>}
      </section>

      <section aria-labelledby="moments-title" className="rounded-lg bg-surface p-5 shadow-1 sm:p-6">
        <h2 id="moments-title" className="text-heading font-semibold">
          Find moments by meaning
        </h2>
        <form
          className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-end"
          onSubmit={(e) => {
            e.preventDefault()
            if (q.trim().length >= 2) search.mutate()
          }}
        >
          <TextField className="flex-1" label="Describe what was said" placeholder="Someone offered to set up the database" value={q} maxLength={200} onChange={(e) => setQ(e.target.value)} />
          <Button type="submit" variant="secondary" icon={Search} disabled={q.trim().length < 2} loading={search.isPending}>
            Find
          </Button>
        </form>
        <div aria-live="polite">
          {search.data &&
            (search.data.items.length ? (
              <HitList hits={search.data.items} label="Matching moments" />
            ) : (
              <p className="mt-4 text-small text-muted">No matching moments.</p>
            ))}
        </div>
        {search.error && <Alert kind="error">{(search.error as Error).message}</Alert>}
      </section>
    </Page>
  )
}
