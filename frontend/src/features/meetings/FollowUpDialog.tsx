import { useMutation, useQuery } from '@tanstack/react-query'
import { useEffect, useId, useRef, useState } from 'react'
import { Alert, Button, TextField } from '../../components/ui'
import { generateFollowUpEmail } from '../../lib/api'
import type { MeetingDetail } from '../../lib/types'

export function FollowUpDialog({
  meeting,
  onClose,
}: {
  meeting: MeetingDetail
  onClose: () => void
}) {
  const id = useId()
  const closeRef = useRef<HTMLButtonElement>(null)
  const [recipientsInput, setRecipientsInput] = useState(() =>
    meeting.participants.filter((p) => p.includes('@')).join(', '),
  )
  const [done, setDone] = useState('')

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [onClose])

  const draft = useQuery({
    queryKey: ['follow-up-draft', meeting.id],
    queryFn: () => generateFollowUpEmail(meeting.id, false),
  })

  const send = useMutation({
    mutationFn: async () => {
      const recips = recipientsInput
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean)
      return generateFollowUpEmail(meeting.id, true, recips.length ? recips : undefined)
    },
    onSuccess: (resp) => {
      if (resp.sent) {
        setDone(`Email successfully dispatched to ${resp.recipients.join(', ')}!`)
      } else {
        setDone('Follow-up drafted (email sending is inactive in offline mode).')
      }
    },
  })

  const copy = useMutation({
    mutationFn: async () => {
      if (draft.data) {
        await navigator.clipboard.writeText(
          `Subject: ${draft.data.subject}\n\n${draft.data.body_text}`,
        )
      }
    },
    onSuccess: () => {
      setDone('Follow-up email copied to clipboard!')
      setTimeout(() => setDone(''), 2500)
    },
  })

  const error = draft.error ?? send.error ?? copy.error

  return (
    <div
      className="fixed inset-0 z-40 flex items-center justify-center bg-scrim p-4"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby={`${id}-t`}
        onClick={(e) => e.stopPropagation()}
        className="flex max-h-[90vh] w-full max-w-2xl flex-col rounded-lg bg-surface shadow-3"
      >
        <div className="flex items-center justify-between border-b border-border p-4">
          <h2 id={`${id}-t`} className="text-heading font-semibold">
            Follow-Up Email Drafter
          </h2>
          <Button ref={closeRef} variant="ghost" onClick={onClose} aria-label="Close dialog">
            <span aria-hidden="true">✕</span>
          </Button>
        </div>

        <div className="flex flex-col gap-3 border-b border-border p-4">
          <TextField
            label="Recipients (comma-separated emails)"
            value={recipientsInput}
            onChange={(e) => setRecipientsInput(e.target.value)}
            placeholder="alice@company.com, bob@company.com"
          />

          <div className="flex flex-wrap gap-2 pt-2">
            <Button
              variant="secondary"
              onClick={() => copy.mutate()}
              disabled={!draft.data || copy.isPending}
            >
              <span aria-hidden="true">⧉</span> Copy Email Draft
            </Button>
            <Button
              onClick={() => send.mutate()}
              disabled={send.isPending || !recipientsInput.trim()}
            >
              <span aria-hidden="true">✉</span> {send.isPending ? 'Sending…' : 'Send via Email'}
            </Button>
          </div>

          {done && (
            <p role="status" className="text-small font-medium text-success">
              {done}
            </p>
          )}
          {error && <Alert kind="error">{(error as Error).message}</Alert>}
        </div>

        <div className="overflow-y-auto bg-sunken p-4 font-sans text-small">
          {draft.isLoading && <p className="text-muted">Generating follow-up draft…</p>}
          {draft.data && (
            <div className="space-y-3">
              <div className="rounded-sm border border-border bg-surface p-3">
                <p className="font-semibold text-text">
                  Subject: <span className="font-normal text-muted">{draft.data.subject}</span>
                </p>
              </div>
              <p className="whitespace-pre-wrap rounded-sm border border-border bg-surface p-4 shadow-1">
                {draft.data.body_text}
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
