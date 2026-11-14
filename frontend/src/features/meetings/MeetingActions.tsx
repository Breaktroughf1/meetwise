import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { Alert, Button } from '../../components/ui'
import { regenerateMeeting } from '../../lib/api'
import type { MeetingDetail } from '../../lib/types'
import { DELETE_BODY, useDeleteMeeting } from './useDeleteMeeting'
import { ExportDialog } from './ExportDialog'

export const REGENERATE_TITLE = 'Regenerate the notes?'
export const REGENERATE_BODY =
  'MeetWise will analyse the transcript again. AI items you have not confirmed or edited will be replaced; items you confirmed or edited are kept.'

export function MeetingActions({ meeting }: { meeting: MeetingDetail }) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [confirming, setConfirming] = useState(false)
  const [regenerating, setRegenerating] = useState(false)
  const [exporting, setExporting] = useState(false)
  const remove = useDeleteMeeting(() => navigate('/', { replace: true }))
  const completed = meeting.status === 'completed'

  const regenerate = useMutation({
    mutationFn: () => regenerateMeeting(meeting.id),
    onSuccess: (status) => {
      setRegenerating(false)
      queryClient.setQueryData(['meeting-status', meeting.id], status)
      queryClient.setQueryData(['meeting', meeting.id], { ...meeting, status: status.status })
    },
    onError: () => setRegenerating(false),
  })
  const error = remove.error ?? regenerate.error

  return (
    <div className="flex flex-col items-start gap-2 sm:items-end">
      <div className="flex flex-wrap gap-2">
        {completed && (
          <Button variant="secondary" onClick={() => setExporting(true)}>
            <span aria-hidden="true">⬇</span> Export
          </Button>
        )}
        {completed && (
          <Button variant="secondary" onClick={() => setRegenerating(true)}>
            <span aria-hidden="true">↻</span> Regenerate analysis
          </Button>
        )}
        <Button variant="ghost" onClick={() => setConfirming(true)}>
          Delete
        </Button>
      </div>
      {error && <Alert kind="error">{(error as Error).message}</Alert>}
      {exporting && <ExportDialog meeting={meeting} onClose={() => setExporting(false)} />}
      {regenerating && (
        <ConfirmDialog
          title={REGENERATE_TITLE}
          body={REGENERATE_BODY}
          confirmLabel="Regenerate"
          busy={regenerate.isPending}
          busyLabel="Starting…"
          onConfirm={() => regenerate.mutate()}
          onCancel={() => setRegenerating(false)}
        />
      )}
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
