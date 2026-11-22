import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { Alert, Button, TextField } from '../../components/ui'
import { askMeetings, semanticSearch, type SearchHit } from '../../lib/api'
import { formatDate, mmss } from '../../lib/dates'

export const NOT_FOUND_ANSWER = "I couldn't find this in your meetings."

function HitList({ hits, label }: { hits: SearchHit[]; label: string }) {
  return (
    <ul aria-label={label} className="mt-2 space-y-2">
      {hits.map((h) => (
        <li key={`${h.meeting_id}-${h.segment_idx}`} className="rounded-md border border-border bg-surface p-3 text-small">
          <Link to={`/meetings/${h.meeting_id}`} className="font-medium text-accent underline">
            {h.title}
          </Link>
          <span className="text-muted">
            {' '}
            · {formatDate(h.meeting_date)} · {mmss(h.start_ms)}
          </span>
          <p className="mt-1 text-text">
            {h.speaker && <span className="font-semibold">{h.speaker}: </span>}
            {h.text}
          </p>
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
    <section aria-labelledby="ask-title" className="max-w-3xl space-y-6">
      <h1 id="ask-title" className="text-title font-semibold">
        Ask your meetings
      </h1>
      <section aria-labelledby="question-title" className="rounded-lg border border-border bg-surface p-5">
        <h2 id="question-title" className="text-heading font-semibold">
          Ask a question
        </h2>
        <p className="mt-1 text-small text-text">
          Answers use only your meetings and show where they come from. AI answers can be wrong: check the sources.
        </p>
        <form
          className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-end"
          onSubmit={(e) => {
            e.preventDefault()
            if (question.trim().length >= 3) ask.mutate()
          }}
        >
          <TextField className="flex-1" label="Question" value={question} maxLength={300} onChange={(e) => setQuestion(e.target.value)} />
          <Button type="submit" disabled={question.trim().length < 3 || ask.isPending}>
            {ask.isPending ? 'Thinking…' : 'Ask'}
          </Button>
        </form>
        <div aria-live="polite">
          {ask.data &&
            (ask.data.found ? (
              <div className="mt-4">
                <p className="whitespace-pre-line text-small">{ask.data.answer}</p>
                <h3 className="mt-3 text-small font-semibold">Sources</h3>
                <HitList hits={ask.data.citations} label="Sources" />
              </div>
            ) : (
              <p className="mt-4 text-small text-text">{NOT_FOUND_ANSWER}</p>
            ))}
        </div>
        {ask.error && <Alert kind="error">{(ask.error as Error).message}</Alert>}
      </section>

      <section aria-labelledby="moments-title" className="rounded-lg border border-border bg-surface p-5">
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
          <TextField className="flex-1" label="Describe what was said" value={q} maxLength={200} onChange={(e) => setQ(e.target.value)} />
          <Button type="submit" variant="secondary" disabled={q.trim().length < 2 || search.isPending}>
            Find
          </Button>
        </form>
        <div aria-live="polite">
          {search.data &&
            (search.data.items.length ? (
              <HitList hits={search.data.items} label="Matching moments" />
            ) : (
              <p className="mt-3 text-small text-text">No matching moments.</p>
            ))}
        </div>
        {search.error && <Alert kind="error">{(search.error as Error).message}</Alert>}
      </section>
    </section>
  )
}
