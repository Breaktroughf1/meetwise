import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { Alert, Button } from '../../components/ui'
import { listWorkspaces, regenerateMeeting, updateMeeting } from '../../lib/api'
import type { MeetingDetail } from '../../lib/types'
import { DELETE_BODY, useDeleteMeeting } from './useDeleteMeeting'
import { ExportDialog } from './ExportDialog'
import { FollowUpDialog } from './FollowUpDialog'
import { ShareDialog } from '../sharing/ShareDialog'

export const REGENERATE_TITLE = 'Regenerate the notes?'
export const REGENERATE_BODY =
  'MeetWise will analyse the transcript again. AI items you have not confirmed or edited will be replaced; items you confirmed or edited are kept.'

export const MOVE_BODY =
  "Members of the workspace will be able to read this meeting. You stay its owner. A meeting can't be moved back to Personal."

export function MeetingActions({ meeting }: { meeting: MeetingDetail }) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [confirming, setConfirming] = useState(false)
  const [regenerating, setRegenerating] = useState(false)
  const [exporting, setExporting] = useState(false)
  const [draftingFollowUp, setDraftingFollowUp] = useState(false)
  const [moving, setMoving] = useState(false)
  const [sharing, setSharing] = useState(false)
  const [target, setTarget] = useState('')
  const workspaces = useQuery({ queryKey: ['workspaces'], queryFn: listWorkspaces, enabled: meeting.is_owner })
  const canMove = meeting.is_owner && !meeting.workspace_id && (workspaces.data?.length ?? 0) > 0
  const move = useMutation({
    mutationFn: () => updateMeeting(meeting.id, { workspace_id: target }),
    onSuccess: (m) => {
      setMoving(false)
      queryClient.setQueryData(['meeting', meeting.id], m)
      void queryClient.invalidateQueries({ queryKey: ['meetings'] })
    },
  })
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
  const error = remove.error ?? regenerate.error ?? move.error

  return (
    <div className="flex flex-col items-start gap-2 sm:items-end">
      <div className="flex flex-wrap gap-2">
        {completed && (
          <Button variant="secondary" onClick={() => setExporting(true)}>
            <span aria-hidden="true">⬇</span> Export
          </Button>
        )}
        {completed && meeting.is_owner && (
          <Button variant="secondary" onClick={() => setDraftingFollowUp(true)}>
            <span aria-hidden="true">✉</span> Draft Follow-up
          </Button>
        )}
        {completed && meeting.is_owner && (
          <Button variant="secondary" onClick={() => setSharing(true)}>
            <span aria-hidden="true">🔗</span> Share
          </Button>
        )}
        {completed && meeting.is_owner && (
          <Button variant="secondary" onClick={() => setRegenerating(true)}>
            <span aria-hidden="true">↻</span> Regenerate analysis
          </Button>
        )}
        {canMove && (
          <Button
            variant="secondary"
            onClick={() => {
              setTarget(workspaces.data![0]!.id)
              setMoving(true)
            }}
          >
            <span aria-hidden="true">◇</span> Move to workspace
          </Button>
        )}
        {meeting.can_delete && (
          <Button variant="ghost" onClick={() => setConfirming(true)}>
            Delete
          </Button>
        )}
      </div>
      {error && <Alert kind="error">{(error as Error).message}</Alert>}
      {moving && workspaces.data && (
        <div className="fixed inset-0 z-40 flex items-center justify-center bg-scrim p-4" onClick={() => setMoving(false)}>
          <form
            role="dialog"
            aria-modal="true"
            aria-labelledby="move-title"
            onClick={(e) => e.stopPropagation()}
            onKeyDown={(e) => e.key === 'Escape' && setMoving(false)}
            onSubmit={(e) => {
              e.preventDefault()
              move.mutate()
            }}
            className="w-full max-w-sm rounded-lg bg-surface p-5 shadow-3"
          >
            <h2 id="move-title" className="text-heading font-semibold">
              Move to a workspace?
            </h2>
            <p className="mt-2 text-small text-text">{MOVE_BODY}</p>
            <label htmlFor="move-target" className="mt-3 block text-small font-medium">
              Workspace
            </label>
            <select
              id="move-target"
              autoFocus
              value={target}
              onChange={(e) => setTarget(e.target.value)}
              className="mt-1 block w-full rounded-md border border-border-strong bg-surface px-3 py-2 text-small"
            >
              {workspaces.data.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name}
                </option>
              ))}
            </select>
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="secondary" onClick={() => setMoving(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={move.isPending}>
                Move meeting
              </Button>
            </div>
          </form>
        </div>
      )}
      {sharing && <ShareDialog meetingId={meeting.id} onClose={() => setSharing(false)} />}
      {exporting && <ExportDialog meeting={meeting} onClose={() => setExporting(false)} />}
      {draftingFollowUp && <FollowUpDialog meeting={meeting} onClose={() => setDraftingFollowUp(false)} />}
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
