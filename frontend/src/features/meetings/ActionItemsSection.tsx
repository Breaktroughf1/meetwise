import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback, useState } from 'react'
import { ConfirmedChip, NeedsReviewChip, NotSpecified, TaskStatusText } from '../../components/badges'
import { Check, Clock, Pencil, Plus } from 'lucide-react'
import { Alert, Button, Chip, Icon } from '../../components/ui'
import { Evidence } from './Evidence'
import { Empty } from './NotesTab'
import {
  confirmDecision,
  createActionItem,
  deleteActionItem,
  getWorkspace,
  updateActionItem,
  type ActionItemPatch,
} from '../../lib/api'
import { formatDate, isoDate } from '../../lib/dates'
import type { ActionItem, MeetingDetail } from '../../lib/types'
import { ActionItemDrawer, type DrawerValues } from './ActionItemDrawer'

export function isOverdue(item: ActionItem, today = isoDate(new Date())): boolean {
  return item.due_date !== null && item.due_date < today && item.status !== 'completed' // BR-15
}

export function OverdueBadge() {
  return (
    <Chip tone="danger" icon={Clock}>
      Overdue
    </Chip>
  )
}

export function DueCell({ item }: { item: ActionItem }) {
  if (item.due_date)
    return (
      <span className="inline-flex flex-wrap items-center gap-1.5">
        <span className="tabular-nums">{formatDate(item.due_date)}</span>
        {isOverdue(item) && <OverdueBadge />}
      </span>
    )
  if (item.due_date_text)
    return (
      <span>
        <NotSpecified /> <span className="text-caption text-muted">(“{item.due_date_text}”)</span>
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
        <div className="mb-3 flex flex-wrap items-center gap-1 sm:absolute sm:top-0 sm:right-0 sm:mb-0 sm:justify-end">
          {unconfirmed.length > 0 && (
            <Button variant="secondary" size="sm" icon={Check} onClick={() => confirmAll.mutate()} loading={confirmAll.isPending}>
              Confirm all ({unconfirmed.length})
            </Button>
          )}
          <Button variant="ghost" size="sm" icon={Plus} onClick={() => setEditing('new')}>
            Add task
          </Button>
        </div>
      )}
      {error && <Alert kind="error">{(error as Error).message}</Alert>}
      {items.length === 0 ? (
        <Empty>No action items.</Empty>
      ) : (
        <ul className="divide-y divide-border">
          {items.map((item) => {
            const review = item.needs_review && !item.confirmed
            return (
              <li key={item.id} className="flex flex-col gap-3 py-4 first:pt-0 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0 flex-1">
                  {readOnly ? (
                    <p className="font-medium text-text [overflow-wrap:anywhere]">{item.task_text}</p>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setEditing(item)}
                      className="group text-left font-medium text-text [overflow-wrap:anywhere] underline-offset-2 hover:underline"
                      aria-label={`Edit: ${item.task_text}`}
                    >
                      {item.task_text}
                      <Icon as={Pencil} size="sm" className="ml-1.5 inline align-[-2px] text-muted opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100" />
                    </button>
                  )}
                  <dl className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-small">
                    <div className="flex items-center gap-1.5">
                      <dt className="text-muted">Owner</dt>
                      <dd>{item.owner ?? <NotSpecified />}</dd>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <dt className="text-muted">Due</dt>
                      <dd>
                        <DueCell item={item} />
                      </dd>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <dt className="sr-only">Status</dt>
                      <dd>
                        <TaskStatusText status={item.status} />
                      </dd>
                    </div>
                    {review && (
                      <div>
                        <dt className="sr-only">Review</dt>
                        <dd>
                          <NeedsReviewChip />
                        </dd>
                      </div>
                    )}
                  </dl>
                  {item.evidence && (
                    <Evidence
                      quote={item.evidence}
                      segmentIdx={item.segment_idx}
                      startMs={item.start_ms ?? null}
                      onOpen={onOpenEvidence}
                      onSeek={onSeekMedia}
                      needsReview={review}
                    />
                  )}
                </div>
                <div className="flex shrink-0 items-center">
                  {item.confirmed ? (
                    <ConfirmedChip />
                  ) : (
                    !readOnly && (
                      <Button
                        variant="secondary"
                        size="sm"
                        icon={Check}
                        onClick={() => patch.mutate({ id: item.id, body: { confirmed: true } })}
                        disabled={patch.isPending}
                        aria-label={`Confirm: ${item.task_text}`}
                      >
                        Confirm
                      </Button>
                    )
                  )}
                </div>
              </li>
            )
          })}
        </ul>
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
      size="sm"
      icon={Check}
      className="shrink-0"
      onClick={() => confirm.mutate()}
      loading={confirm.isPending}
      aria-label={`Confirm decision: ${decision.decision_text}`}
    >
      Confirm
    </Button>
  )
}
