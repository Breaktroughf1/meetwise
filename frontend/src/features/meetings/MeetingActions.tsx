import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { Alert, Button } from '../../components/ui'
import { exportMarkdown } from '../../lib/api'
import type { MeetingDetail } from '../../lib/types'
import { DELETE_BODY, useDeleteMeeting } from './useDeleteMeeting'

export function MeetingActions({ meeting }: { meeting: MeetingDetail }) {
  const navigate = useNavigate()
  const [confirming, setConfirming] = useState(false)
  const [copied, setCopied] = useState(false)
  const remove = useDeleteMeeting(() => navigate('/', { replace: true }))
  const completed = meeting.status === 'completed'

  const download = useMutation({
    mutationFn: () => exportMarkdown(meeting.id),
    onSuccess: ({ text, filename }) => {
      const url = URL.createObjectURL(new Blob([text], { type: 'text/markdown' }))
      const a = document.createElement('a')
      a.href = url
      a.download = filename
      a.click()
      URL.revokeObjectURL(url)
    },
  })
  const copy = useMutation({
    mutationFn: async () => {
      const { text } = await exportMarkdown(meeting.id)
      await navigator.clipboard.writeText(text)
    },
    onSuccess: () => {
      setCopied(true)
      setTimeout(() => setCopied(false), 2500)
    },
  })
  const error = download.error ?? copy.error ?? remove.error

  return (
    <div className="flex flex-col items-start gap-2 sm:items-end">
      <div className="flex flex-wrap gap-2">
        {completed && (
          <>
            <Button variant="secondary" onClick={() => download.mutate()} disabled={download.isPending}>
              <span aria-hidden="true">⬇</span> Download Markdown
            </Button>
            <Button variant="secondary" onClick={() => copy.mutate()} disabled={copy.isPending}>
              <span aria-hidden="true">⧉</span> {copied ? 'Copied' : 'Copy Markdown'}
            </Button>
            <Button variant="secondary" onClick={() => window.print()}>
              <span aria-hidden="true">⎙</span> Print / Save as PDF
            </Button>
          </>
        )}
        <Button variant="ghost" onClick={() => setConfirming(true)}>
          Delete
        </Button>
      </div>
      <span className="sr-only" role="status" aria-live="polite">
        {copied ? 'Markdown copied to the clipboard' : ''}
      </span>
      {error && <Alert kind="error">{(error as Error).message}</Alert>}
      {confirming && (
        <ConfirmDialog
          title={`Delete “${meeting.title}”?`}
          body={DELETE_BODY}
          confirmLabel="Delete meeting"
          busy={remove.isPending}
          onConfirm={() => remove.mutate(meeting.id)}
          onCancel={() => setConfirming(false)}
        />
      )}
    </div>
  )
}
