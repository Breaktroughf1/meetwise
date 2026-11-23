import { Trash } from 'lucide-react'
import { Evidence } from './Evidence'
import { useId, useRef, useState, type FormEvent } from 'react'
import { Alert, Button, Dialog, SegmentedControl, SelectField, TextArea, TextField } from '../../components/ui'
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
  const taskRef = useRef<HTMLTextAreaElement>(null)
  const [task, setTask] = useState(item?.task_text ?? '')
  const [owner, setOwner] = useState(item?.owner ?? '')
  const [due, setDue] = useState(item?.due_date ?? '')
  const [status, setStatus] = useState<TaskStatus>(item?.status ?? 'pending')
  const [linked, setLinked] = useState(item?.owner_user_id ?? '')
  const linkId = useId()
  const [confirmDelete, setConfirmDelete] = useState(false)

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

  const formId = `${titleId}-form`
  return (
    <Dialog
      variant="sheet"
      title={item ? 'Edit action item' : 'New action item'}
      onClose={onClose}
      initialFocus={taskRef}
      footer={
        <>
          {item && onDelete && (
            <Button
              variant={confirmDelete ? 'danger' : 'danger-quiet'}
              icon={Trash}
              className="mr-auto"
              onClick={() => (confirmDelete ? onDelete() : setConfirmDelete(true))}
            >
              {confirmDelete ? 'Confirm delete' : 'Delete'}
            </Button>
          )}
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" form={formId} disabled={Boolean(taskError)} loading={saving}>
            {saving ? 'Saving…' : 'Save'}
          </Button>
        </>
      }
    >
      <form id={formId} onSubmit={submit} className="space-y-5" noValidate>
        {error && <Alert kind="error">{error}</Alert>}
        <TextArea
          ref={taskRef}
          id={`${titleId}-task`}
          label="Task"
          value={task}
          maxLength={300}
          rows={3}
          onChange={(e) => setTask(e.target.value)}
          error={taskError}
        />
        <TextField
          label="Owner"
          value={owner}
          maxLength={100}
          list={listId}
          onChange={(e) => setOwner(e.target.value)}
          hint="Leave empty if nobody was assigned."
        />
        <datalist id={listId}>
          {suggestions.map((sg) => (
            <option key={sg} value={sg} />
          ))}
        </datalist>
        {members && (
          <SelectField
            id={linkId}
            label="Linked member"
            value={linked}
            onChange={(e) => setLinked(e.target.value)}
            hint="The linked member sees this task in My Tasks and can update its status."
          >
            <option value="">Not linked</option>
            {members.map((m) => (
              <option key={m.user_id} value={m.user_id}>
                {m.label}
              </option>
            ))}
          </SelectField>
        )}
        <TextField
          label="Due date"
          type="date"
          value={due}
          onChange={(e) => setDue(e.target.value)}
          hint={item?.due_date_text ? <>Original wording: <span className="italic">“{item.due_date_text}”</span></> : undefined}
          trailing={
            <Button variant="secondary" onClick={() => setDue('')} disabled={!due}>
              Clear
            </Button>
          }
        />
        <SegmentedControl
          legend="Status"
          name={`${titleId}-status`}
          value={status}
          onChange={setStatus}
          options={STATUSES.map((st) => ({ value: st.value, label: st.label }))}
        />
        {item?.evidence && (
          <div>
            <p className="text-small font-medium">Evidence</p>
            <Evidence
              quote={item.evidence}
              segmentIdx={item.segment_idx}
              startMs={item.start_ms ?? null}
              needsReview={item.needs_review && !item.confirmed}
              onOpen={(idx) => {
                onClose()
                onOpenEvidence?.(idx)
              }}
            />
          </div>
        )}
      </form>
    </Dialog>
  )
}
