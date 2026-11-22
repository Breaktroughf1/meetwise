import { useEffect, useId, useRef, useState, type FormEvent } from 'react'
import { Alert, Button, TextField } from '../../components/ui'
import type { ActionItemPatch } from '../../lib/api'
import type { ActionItem, TaskStatus } from '../../lib/types'

const STATUSES: { value: TaskStatus; label: string }[] = [
  { value: 'pending', label: 'Pending' },
  { value: 'in_progress', label: 'In progress' },
  { value: 'completed', label: 'Completed' },
]

export type DrawerValues = Required<Omit<ActionItemPatch, 'confirmed' | 'owner_user_id'>> &
  Pick<ActionItemPatch, 'owner_user_id'>
export type LinkableMember = { user_id: string; label: string }

/** S-06 action-item editor. `item` null = new task. */
export function ActionItemDrawer({
  item,
  suggestions,
  saving,
  error,
  onSave,
  onDelete,
  onClose,
  onOpenEvidence,
  members,
}: {
  item: ActionItem | null
  suggestions: string[]
  /** TEAM-04: workspace members the owner can be linked to (workspace meetings only). */
  members?: LinkableMember[]
  saving: boolean
  error: string | null
  onSave: (values: DrawerValues) => void
  onDelete?: () => void
  onClose: () => void
  onOpenEvidence?: (idx: number) => void
}) {
  const titleId = useId()
  const listId = useId()
  const panel = useRef<HTMLDivElement>(null)
  const [task, setTask] = useState(item?.task_text ?? '')
  const [owner, setOwner] = useState(item?.owner ?? '')
  const [due, setDue] = useState(item?.due_date ?? '')
  const [status, setStatus] = useState<TaskStatus>(item?.status ?? 'pending')
  const [linked, setLinked] = useState(item?.owner_user_id ?? '')
  const linkId = useId()
  const [confirmDelete, setConfirmDelete] = useState(false)

  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null
    panel.current?.querySelector<HTMLElement>('input, textarea, button')?.focus()
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('keydown', onKey)
      previous?.focus?.()
    }
  }, [onClose])

  const taskError = task.trim() === '' ? 'Enter the task.' : task.length > 300 ? 'Use 300 characters or fewer.' : undefined

  function submit(e: FormEvent) {
    e.preventDefault()
    if (taskError) return
    onSave({
      task_text: task.trim(),
      owner: owner.trim() || null,
      due_date: due || null,
      status,
      ...(members ? { owner_user_id: linked || null } : {}),
    })
  }

  return (
    <div className="fixed inset-0 z-30 flex justify-end bg-scrim" onClick={onClose}>
      <div
        ref={panel}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        onClick={(e) => e.stopPropagation()}
        className="h-full w-full max-w-md overflow-y-auto bg-surface p-6 shadow-3"
      >
        <h2 id={titleId} className="text-heading font-semibold">
          {item ? 'Edit action item' : 'New action item'}
        </h2>
        <form onSubmit={submit} className="mt-4 space-y-4" noValidate>
          {error && <Alert kind="error">{error}</Alert>}
          <div>
            <label htmlFor={`${titleId}-task`} className="block text-small font-medium">
              Task
            </label>
            <textarea
              id={`${titleId}-task`}
              value={task}
              maxLength={300}
              rows={3}
              onChange={(e) => setTask(e.target.value)}
              aria-invalid={taskError ? true : undefined}
              className="mt-1 block w-full rounded-md border border-border-strong px-3 py-2 text-small"
            />
            {taskError && <p className="mt-1 text-small text-danger">⚠ {taskError}</p>}
          </div>
          <TextField
            label="Owner"
            value={owner}
            maxLength={100}
            list={listId}
            onChange={(e) => setOwner(e.target.value)}
            hint="Leave empty if nobody was assigned."
          />
          <datalist id={listId}>
            {suggestions.map((s) => (
              <option key={s} value={s} />
            ))}
          </datalist>
          {members && (
            <div>
              <label htmlFor={linkId} className="block text-small font-medium text-text">
                Linked member
              </label>
              <select
                id={linkId}
                value={linked}
                onChange={(e) => setLinked(e.target.value)}
                className="mt-1 block w-full rounded-md border border-border-strong bg-surface px-3 py-2 text-small"
                aria-describedby={`${linkId}-hint`}
              >
                <option value="">Not linked</option>
                {members.map((m) => (
                  <option key={m.user_id} value={m.user_id}>
                    {m.label}
                  </option>
                ))}
              </select>
              <p id={`${linkId}-hint`} className="mt-1 text-caption text-muted">
                The linked member sees this task in My Tasks and can update its status.
              </p>
            </div>
          )}
          <TextField
            label="Due date"
            type="date"
            value={due}
            onChange={(e) => setDue(e.target.value)}
            trailing={
              <Button variant="secondary" onClick={() => setDue('')} disabled={!due}>
                Clear
              </Button>
            }
          />
          {item?.due_date_text && (
            <p className="text-small text-muted">
              Original wording: <span className="italic">“{item.due_date_text}”</span>
            </p>
          )}
          <fieldset>
            <legend className="text-small font-medium">Status</legend>
            <div className="mt-1 flex flex-wrap gap-4">
              {STATUSES.map((s) => (
                <label key={s.value} className="flex items-center gap-2 text-small">
                  <input
                    type="radio"
                    name="status"
                    value={s.value}
                    checked={status === s.value}
                    onChange={() => setStatus(s.value)}
                  />
                  {s.label}
                </label>
              ))}
            </div>
          </fieldset>
          {item?.evidence && (
            <div className="text-small text-muted">
              <p className="font-medium text-text">Evidence</p>
              <p className="italic">“{item.evidence}”</p>
              {item.segment_idx !== null && onOpenEvidence && (
                <button
                  type="button"
                  className="mt-1 text-accent underline"
                  onClick={() => {
                    onClose()
                    onOpenEvidence(item.segment_idx!)
                  }}
                >
                  Go to transcript
                </button>
              )}
            </div>
          )}
          <div className="flex flex-wrap gap-2 pt-2">
            <Button type="submit" disabled={saving || Boolean(taskError)}>
              {saving ? 'Saving…' : 'Save'}
            </Button>
            <Button variant="secondary" onClick={onClose}>
              Cancel
            </Button>
            {item && onDelete && (
              <Button
                variant="danger"
                className="ml-auto"
                onClick={() => (confirmDelete ? onDelete() : setConfirmDelete(true))}
              >
                {confirmDelete ? 'Confirm delete' : 'Delete'}
              </Button>
            )}
          </div>
        </form>
      </div>
    </div>
  )
}
