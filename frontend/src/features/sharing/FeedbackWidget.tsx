import { ThumbsDown, ThumbsUp } from 'lucide-react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Alert, Button, Icon } from '../../components/ui'
import { getFeedback, sendFeedback, type Feedback } from '../../lib/api'

/** ENG-02: thumbs up/down on the notes plus an optional comment (stored with the meeting). */
export function FeedbackWidget({ meetingId }: { meetingId: string }) {
  const queryClient = useQueryClient()
  const current = useQuery({ queryKey: ['feedback', meetingId], queryFn: () => getFeedback(meetingId) })
  const [rating, setRating] = useState<Feedback['rating'] | null>(null)
  const [comment, setComment] = useState('')
  const [sent, setSent] = useState(false)
  const chosen = rating ?? current.data?.rating ?? null
  const send = useMutation({
    mutationFn: () => sendFeedback(meetingId, { rating: chosen!, comment: comment.trim() || null }),
    onSuccess: (f) => {
      queryClient.setQueryData(['feedback', meetingId], f)
      setSent(true)
    },
  })
  return (
    <section aria-labelledby="fb-title" className="rounded-lg border border-border bg-surface p-5">
      <h2 id="fb-title" className="text-heading font-semibold">
        Were these notes useful?
      </h2>
      <div className="mt-2 flex gap-2" role="group" aria-label="Rate these notes">
        {(['up', 'down'] as const).map((r) => (
          <Button
            key={r}
            variant={chosen === r ? 'primary' : 'secondary'}
            aria-pressed={chosen === r}
            onClick={() => {
              setRating(r)
              setSent(false)
            }}
          >
            <Icon as={r === 'up' ? ThumbsUp : ThumbsDown} size="sm" /> {r === 'up' ? 'Useful' : 'Not useful'}
          </Button>
        ))}
      </div>
      {chosen && (
        <form
          className="mt-3 space-y-2"
          onSubmit={(e) => {
            e.preventDefault()
            send.mutate()
          }}
        >
          <label htmlFor="fb-comment" className="block text-small font-medium">
            Anything we should improve? (optional)
          </label>
          <textarea id="fb-comment" value={comment} maxLength={1000} rows={2} onChange={(e) => setComment(e.target.value)} className="block w-full rounded-md border border-border-strong px-3 py-2 text-small" />
          <Button type="submit" variant="secondary" disabled={send.isPending}>
            Send feedback
          </Button>
          <span role="status" aria-live="polite" className="ml-2 text-small text-success">
            {sent ? 'Thanks for the feedback' : ''}
          </span>
        </form>
      )}
      {send.error && <Alert kind="error">{(send.error as Error).message}</Alert>}
    </section>
  )
}
