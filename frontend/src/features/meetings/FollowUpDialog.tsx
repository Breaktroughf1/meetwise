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
      className="fixed inset-0 z-40 flex items-center justify-center bg-slate-900/40 p-4"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby={`${id}-t`}
        onClick={(e) => e.stopPropagation()}
        className="flex max-h-[90vh] w-full max-w-2xl flex-col rounded-xl bg-white shadow-xl"
      >
        <div className="flex items-center justify-between border-b border-slate-200 p-4">
          <h2 id={`${id}-t`} className="text-lg font-semibold">
            Follow-Up Email Drafter
          </h2>
          <Button ref={closeRef} variant="ghost" onClick={onClose} aria-label="Close dialog">
            <span aria-hidden="true">✕</span>
          </Button>
        </div>

        <div className="flex flex-col gap-3 border-b border-slate-200 p-4">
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
            <p role="status" className="text-sm font-medium text-emerald-700">
              {done}
            </p>
          )}
          {error && <Alert kind="error">{(error as Error).message}</Alert>}
        </div>

        <div className="overflow-y-auto bg-slate-50 p-4 font-sans text-sm">
          {draft.isLoading && <p className="text-slate-500">Generating follow-up draft…</p>}
          {draft.data && (
            <div className="space-y-3">
              <div className="rounded border border-slate-200 bg-white p-3">
                <p className="font-semibold text-slate-800">
                  Subject: <span className="font-normal text-slate-600">{draft.data.subject}</span>
                </p>
              </div>
              <div
                className="rounded border border-slate-200 bg-white p-4 shadow-sm"
                dangerouslySetInnerHTML={{ __html: draft.data.body_html }}
              />
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
