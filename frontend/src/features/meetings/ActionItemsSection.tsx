import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback, useState } from 'react'
import { ConfirmedChip, NeedsReviewChip, NotSpecified, TaskStatusText } from '../../components/badges'
import { Alert, Button } from '../../components/ui'
import {
  confirmDecision,
  createActionItem,
  deleteActionItem,
  getWorkspace,
  updateActionItem,
  type ActionItemPatch,
} from '../../lib/api'
import { formatDate, isoDate, mmss } from '../../lib/dates'
import type { ActionItem, MeetingDetail } from '../../lib/types'
import { ActionItemDrawer, type DrawerValues } from './ActionItemDrawer'

export function isOverdue(item: ActionItem, today = isoDate(new Date())): boolean {
  return item.due_date !== null && item.due_date < today && item.status !== 'completed' // BR-15
}

export function OverdueBadge() {
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-red-300 bg-red-50 px-2 py-0.5 text-xs font-medium text-red-800">
      <span aria-hidden="true">⏰</span>Overdue
    </span>
  )
}

export function DueCell({ item }: { item: ActionItem }) {
  if (item.due_date)
    return (
      <span className="flex flex-wrap items-center gap-1">
        {formatDate(item.due_date)}
        {isOverdue(item) && <OverdueBadge />}
      </span>
    )
  if (item.due_date_text)
    return (
      <span>
        <NotSpecified /> <span className="text-xs text-slate-500">(“{item.due_date_text}”)</span>
      </span>
    )
  return <NotSpecified />
}

export function ActionItemsSection({
  meeting,
  onOpenEvidence,
  onSeekMedia,
}: {
  meeting: MeetingDetail
  onOpenEvidence: (idx: number) => void
  onSeekMedia?: (ms: number) => void
}) {
  const queryClient = useQueryClient()
  const [editing, setEditing] = useState<ActionItem | 'new' | null>(null)
  const readOnly = !meeting.is_owner // workspace members read; the owner edits (TEAM-02)
  const workspace = useQuery({
    queryKey: ['workspace', meeting.workspace_id],
    queryFn: () => getWorkspace(meeting.workspace_id!),
    enabled: Boolean(meeting.workspace_id) && meeting.is_owner,
  })
  const members = workspace.data?.members.map((m) => ({ user_id: m.user_id, label: m.label }))
  const items = meeting.action_items
  const unconfirmed = items.filter((i) => !i.confirmed)
  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ['meeting', meeting.id] })
    void queryClient.invalidateQueries({ queryKey: ['meetings'] })
    void queryClient.invalidateQueries({ queryKey: ['dashboard'] })
    void queryClient.invalidateQueries({ queryKey: ['tasks'] })
  }

  const patch = useMutation({
    mutationFn: ({ id, body }: { id: string; body: ActionItemPatch }) =>
      updateActionItem(meeting.id, id, body),
    onSuccess: refresh,
  })
  const confirmAll = useMutation({
    mutationFn: async () => {
      for (const i of unconfirmed) await updateActionItem(meeting.id, i.id, { confirmed: true })
    },
    onSettled: refresh,
  })
  const save = useMutation({
    mutationFn: async (values: DrawerValues) => {
      if (editing === 'new') return createActionItem(meeting.id, values)
      if (editing) return updateActionItem(meeting.id, editing.id, values)
    },
    onSuccess: () => {
      setEditing(null)
      refresh()
    },
  })
  const remove = useMutation({
    mutationFn: (id: string) => deleteActionItem(meeting.id, id),
    onSuccess: () => {
      setEditing(null)
      refresh()
    },
  })
  const close = useCallback(() => {
    setEditing(null)
    save.reset()
    remove.reset()
  }, [save, remove])

  const suggestions = [...new Set(meeting.participants)]
  const error = patch.error ?? confirmAll.error

  return (
    <div>
      {!readOnly && (
      <div className="mb-3 flex flex-wrap items-center gap-2">
        {unconfirmed.length > 0 && (
          <Button variant="secondary" onClick={() => confirmAll.mutate()} disabled={confirmAll.isPending}>
            <span aria-hidden="true">✓</span> Confirm all ({unconfirmed.length})
          </Button>
        )}
        <Button variant="ghost" onClick={() => setEditing('new')}>
          <span aria-hidden="true">＋</span> Add task
        </Button>
      </div>
      )}
      {error && <Alert kind="error">{(error as Error).message}</Alert>}
      {items.length === 0 ? (
        <p className="text-sm text-slate-500">No action items.</p>
      ) : (
        <div className="relative overflow-x-auto">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th scope="col" className="py-2 pr-3">Task</th>
                <th scope="col" className="py-2 pr-3">Owner</th>
                <th scope="col" className="py-2 pr-3">Due</th>
                <th scope="col" className="py-2 pr-3">Status</th>
                <th scope="col" className="py-2 pr-3">Review</th>
                <th scope="col" className="py-2"><span className="sr-only">Actions</span></th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id} className="border-b border-slate-100 align-top hover:bg-slate-50">
                  <td className="py-2 pr-3">
                    {readOnly ? (
                      <span className="font-medium text-slate-900">{item.task_text}</span>
                    ) : (
                      <button
                        type="button"
                        onClick={() => setEditing(item)}
                        className="text-left font-medium text-slate-900 underline-offset-2 hover:underline"
                        aria-label={`Edit: ${item.task_text}`}
                      >
                        {item.task_text}
                      </button>
                    )}
                    {item.evidence && item.segment_idx !== null && (
                      <div className="mt-1 flex items-center gap-1.5">
                        {onSeekMedia && item.start_ms !== null && item.start_ms !== undefined && (
                          <button
                            type="button"
                            onClick={() => onSeekMedia(item.start_ms!)}
                            className="rounded bg-indigo-50 px-1 py-0.5 font-mono text-[10px] font-semibold text-indigo-700 hover:bg-indigo-100"
                            title="Play recording at timestamp"
                            aria-label={`Play recording at ${mmss(item.start_ms)}`}
                          >
                            ▶ {mmss(item.start_ms)}
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => onOpenEvidence(item.segment_idx!)}
                          className="block text-left text-xs italic text-slate-500 hover:underline"
                        >
                          “{item.evidence}”
                        </button>
                      </div>
                    )}
                  </td>
                  <td className="py-2 pr-3">{item.owner ?? <NotSpecified />}</td>
                  <td className="py-2 pr-3"><DueCell item={item} /></td>
                  <td className="py-2 pr-3"><TaskStatusText status={item.status} /></td>
                  <td className="py-2 pr-3">
                    {item.confirmed ? <ConfirmedChip /> : item.needs_review ? <NeedsReviewChip /> : null}
                  </td>
                  <td className="py-2 text-right">
                    {!item.confirmed && !readOnly && (
                      <Button
                        variant="secondary"
                        className="px-3 py-1"
                        onClick={() => patch.mutate({ id: item.id, body: { confirmed: true } })}
                        disabled={patch.isPending}
                        aria-label={`Confirm: ${item.task_text}`}
                      >
                        Confirm
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {editing && (
        <ActionItemDrawer
          item={editing === 'new' ? null : editing}
          suggestions={suggestions}
          saving={save.isPending || remove.isPending}
          error={save.error || remove.error ? ((save.error ?? remove.error) as Error).message : null}
          onSave={(v) => save.mutate(v)}
          onDelete={editing === 'new' ? undefined : () => remove.mutate(editing.id)}
          onClose={close}
          onOpenEvidence={onOpenEvidence}
          members={meeting.workspace_id ? members : undefined}
        />
      )}
    </div>
  )
}

export function DecisionConfirm({
  meetingId,
  decision,
}: {
  meetingId: string
  decision: { id: string; confirmed: boolean; decision_text: string }
}) {
  const queryClient = useQueryClient()
  const confirm = useMutation({
    mutationFn: () => confirmDecision(meetingId, decision.id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['meeting', meetingId] }),
  })
  if (decision.confirmed) return <ConfirmedChip />
  return (
    <Button
      variant="secondary"
      className="shrink-0 px-3 py-1"
      onClick={() => confirm.mutate()}
      disabled={confirm.isPending}
      aria-label={`Confirm decision: ${decision.decision_text}`}
    >
      Confirm
    </Button>
  )
}
