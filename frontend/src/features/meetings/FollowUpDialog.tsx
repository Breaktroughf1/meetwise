import { useMutation, useQuery } from '@tanstack/react-query'
import { Copy, Send } from 'lucide-react'
import { useState } from 'react'
import { Alert, Button, Dialog, LoadingRegion, Skeleton, TextField } from '../../components/ui'
import { generateFollowUpEmail } from '../../lib/api'
import type { MeetingDetail } from '../../lib/types'

export function FollowUpDialog({
  meeting,
  onClose,
}: {
  meeting: MeetingDetail
  onClose: () => void
}) {
  const [recipientsInput, setRecipientsInput] = useState(() =>
    meeting.participants.filter((p) => p.includes('@')).join(', '),
  )
  const [done, setDone] = useState('')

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
        setDone(`Email sent to ${resp.recipients.join(', ')}.`)
      } else {
        setDone('Draft ready. Email sending is off on this server, so copy the draft instead.')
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
      setDone('Email draft copied to the clipboard.')
      setTimeout(() => setDone(''), 2500)
    },
  })

  const error = draft.error ?? send.error ?? copy.error

  return (
    <Dialog
      title="Draft a follow-up email"
      size="lg"
      onClose={onClose}
      closeLabel="Close dialog"
      footer={
        <>
          <Button variant="secondary" icon={Copy} onClick={() => copy.mutate()} disabled={!draft.data} loading={copy.isPending}>
            Copy email draft
          </Button>
          <Button icon={Send} onClick={() => send.mutate()} disabled={!recipientsInput.trim()} loading={send.isPending}>
            {send.isPending ? 'Sending…' : 'Send email'}
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <TextField
          label="Recipients"
          hint="Separate email addresses with commas."
          value={recipientsInput}
          onChange={(e) => setRecipientsInput(e.target.value)}
          placeholder="alice@company.com, bob@company.com"
        />
        <p role="status" aria-live="polite" className="min-h-5 text-small font-medium text-success">
          {done}
        </p>
        {error && <Alert kind="error">{(error as Error).message}</Alert>}
        {draft.isLoading && (
          <LoadingRegion label="Drafting the email" className="space-y-2 rounded-md bg-sunken p-4">
            <Skeleton className="h-4 w-2/3" />
            <Skeleton className="h-3 w-full" />
            <Skeleton className="h-3 w-5/6" />
            <Skeleton className="h-3 w-3/4" />
          </LoadingRegion>
        )}
        {draft.data && (
          <div className="rounded-md bg-sunken p-4">
            <p className="text-small">
              <span className="font-semibold">Subject:</span> {draft.data.subject}
            </p>
            <p className="mt-3 border-t border-border pt-3 text-small whitespace-pre-wrap">{draft.data.body_text}</p>
          </div>
        )}
      </div>
    </Dialog>
  )
}
