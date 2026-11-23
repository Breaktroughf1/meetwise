import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { Download, Mail, RefreshCw, Share2, Trash, Users } from 'lucide-react'
import { Alert, Button, Dialog, Menu, SelectField, type MenuItem } from '../../components/ui'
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

  const items: MenuItem[] = [
    ...(completed && meeting.is_owner
      ? [
          { label: 'Draft follow-up email', icon: Mail, onSelect: () => setDraftingFollowUp(true) },
          { label: 'Regenerate analysis', icon: RefreshCw, onSelect: () => setRegenerating(true) },
        ]
      : []),
    ...(canMove
      ? [
          {
            label: 'Move to workspace',
            icon: Users,
            onSelect: () => {
              setTarget(workspaces.data![0]!.id)
              setMoving(true)
            },
          },
        ]
      : []),
    ...(meeting.can_delete
      ? [{ label: 'Delete meeting', icon: Trash, tone: 'danger' as const, separated: true, onSelect: () => setConfirming(true) }]
      : []),
  ]

  return (
    <div className="flex flex-col items-start gap-2 sm:items-end">
      <div className="flex flex-wrap items-center gap-2">
        {completed && (
          <Button variant="secondary" icon={Download} onClick={() => setExporting(true)}>
            Export
          </Button>
        )}
        {completed && meeting.is_owner && (
          <Button icon={Share2} onClick={() => setSharing(true)}>
            Share
          </Button>
        )}
        {items.length > 0 && <Menu label="More actions" items={items} />}
      </div>
      {error && <Alert kind="error">{(error as Error).message}</Alert>}
      {moving && workspaces.data && (
        <Dialog
          title="Move to a workspace?"
          description={MOVE_BODY}
          size="sm"
          onClose={() => setMoving(false)}
          footer={
            <>
              <Button variant="secondary" onClick={() => setMoving(false)}>
                Cancel
              </Button>
              <Button type="submit" form="move-form" loading={move.isPending}>
                Move meeting
              </Button>
            </>
          }
        >
          <form
            id="move-form"
            onSubmit={(e) => {
              e.preventDefault()
              move.mutate()
            }}
          >
            <SelectField id="move-target" label="Workspace" value={target} onChange={(e) => setTarget(e.target.value)}>
              {workspaces.data.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name}
                </option>
              ))}
            </SelectField>
          </form>
        </Dialog>
      )}
      {sharing && <ShareDialog meetingId={meeting.id} onClose={() => setSharing(false)} />}
      {exporting && <ExportDialog meeting={meeting} onClose={() => setExporting(false)} />}
      {draftingFollowUp && <FollowUpDialog meeting={meeting} onClose={() => setDraftingFollowUp(false)} />}
      {regenerating && (
        <ConfirmDialog
          title={REGENERATE_TITLE}
          body={REGENERATE_BODY}
          confirmLabel="Regenerate"
          tone="primary"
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
