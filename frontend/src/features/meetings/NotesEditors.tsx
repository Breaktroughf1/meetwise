import { Check, Pencil, Trash } from 'lucide-react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useId, useRef, useState } from 'react'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { EditedChip } from '../../components/badges'
import { Alert, Button, IconButton, TextField } from '../../components/ui'
import { createDecision, deleteDecision, editDecision, patchAnalysis } from '../../lib/api'
import { MESSAGES } from '../../lib/messages'
import type { Analysis, Decision, MeetingDetail, Topic } from '../../lib/types'

// REV-02: inline editing with autosave. Changes are saved 1 s after typing stops (PRD: within
// 2 s) and when the editor is closed. All text stays plain text (CLAUDE.md rule 4).
export const AUTOSAVE_MS = 1000
type SaveState = 'idle' | 'saving' | 'saved' | 'error'

export function useAutosave<T>(save: (value: T) => Promise<unknown>, delay = AUTOSAVE_MS) {
  const [state, setState] = useState<SaveState>('idle')
  const [error, setError] = useState<string | null>(null)
  const pending = useRef<{ value: T } | null>(null)
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const saveRef = useRef(save)
  useEffect(() => {
    saveRef.current = save
  }, [save])

  const flush = useCallback(async () => {
    if (timer.current) clearTimeout(timer.current)
    timer.current = null
    const next = pending.current
    if (!next) return true
    pending.current = null
    setState('saving')
    try {
      await saveRef.current(next.value)
      setState('saved')
      setError(null)
      return true
    } catch (e) {
      setState('error')
      setError((e as Error).message)
      return false
    }
  }, [])

  const schedule = useCallback(
    (value: T) => {
      pending.current = { value }
      if (timer.current) clearTimeout(timer.current)
      timer.current = setTimeout(() => void flush(), delay)
    },
    [delay, flush],
  )

  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current)
    },
    [],
  )
  return { schedule, flush, state, error }
}

function SaveStatus({ state, error }: { state: SaveState; error: string | null }) {
  return (
    <>
      <span role="status" aria-live="polite" className="text-caption text-muted">
        {state === 'saving' ? 'Saving…' : state === 'saved' ? 'All changes saved' : ''}
      </span>
      {state === 'error' && error && <Alert kind="error">{error}</Alert>}
    </>
  )
}

function useSetAnalysis(meetingId: string) {
  const queryClient = useQueryClient()
  return useCallback(
    (analysis: Analysis) =>
      queryClient.setQueryData<MeetingDetail>(['meeting', meetingId], (m) =>
        m ? { ...m, analysis } : m,
      ),
    [meetingId, queryClient],
  )
}

const lines = (text: string) =>
  text
    .split('\n')
    .map((l) => l.trim())
    .filter(Boolean)

type Section = 'overview' | 'key_points' | 'open_questions'

/** Header row for an editable section: the "Edited" chip and the Edit / Done button. */
function EditBar({
  label,
  editing,
  edited,
  onEdit,
  onDone,
}: {
  label: string
  editing: boolean
  edited: boolean
  onEdit: () => void
  onDone: () => void
}) {
  return (
    // Sits in the section's heading row (the section wrapper is the positioning context).
    <div className="absolute top-0 right-0 flex items-center gap-2">
      {edited && <EditedChip />}
      {editing ? (
        <Button variant="secondary" size="sm" icon={Check} onClick={onDone}>
          Done
        </Button>
      ) : (
        <Button variant="ghost" size="sm" icon={Pencil} onClick={onEdit} aria-label={`Edit ${label}`}>
          Edit
        </Button>
      )}
    </div>
  )
}

function useSectionEditor<T>(meeting: MeetingDetail, section: Section, toPatch: (v: T) => object) {
  const setAnalysis = useSetAnalysis(meeting.id)
  const save = useCallback(
    async (value: T) => setAnalysis(await patchAnalysis(meeting.id, toPatch(value))),
    [meeting.id, setAnalysis, toPatch],
  )
  const autosave = useAutosave<T>(save)
  const [editing, setEditing] = useState(false)
  const edited = meeting.analysis?.edited_sections?.includes(section) ?? false
  const done = async () => {
    if (await autosave.flush()) setEditing(false)
  }
  return { ...autosave, editing, setEditing, edited, done }
}

const overviewPatch = (v: string) => ({ overview: v })

export function OverviewEditor({ meeting }: { meeting: MeetingDetail }) {
  const a = meeting.analysis!
  const ed = useSectionEditor<string>(meeting, 'overview', overviewPatch)
  const [text, setText] = useState(a.overview)
  const id = useId()
  return (
    <div>
      <EditBar label="overview" editing={ed.editing} edited={ed.edited} onEdit={() => {
        setText(a.overview)
        ed.setEditing(true)
      }} onDone={() => void ed.done()} />
      {ed.editing ? (
        <>
          <label htmlFor={id} className="sr-only">
            Overview
          </label>
          <textarea
            id={id}
            value={text}
            maxLength={3000}
            rows={6}
            className="block w-full rounded-md border border-border-strong px-3 py-2 text-small"
            onChange={(e) => {
              setText(e.target.value)
              if (e.target.value.trim()) ed.schedule(e.target.value)
            }}
          />
          {!text.trim() && <p className="mt-1 text-small text-danger">{MESSAGES['E-GEN-03']}</p>}
        </>
      ) : (
        <p className="text-small leading-6 whitespace-pre-line">{a.overview}</p>
      )}
      <SaveStatus state={ed.state} error={ed.error} />
    </div>
  )
}

type DraftTopic = { topic: string; points: string }
const toDraft = (t: Topic[]): DraftTopic[] => t.map((x) => ({ topic: x.topic, points: x.points.join('\n') }))
/** Topics with a name and 1–5 points are saved; a half-typed topic is skipped until complete. */
export function topicsFromDraft(draft: DraftTopic[]): Topic[] {
  return draft
    .map((d) => ({ topic: d.topic.trim(), points: lines(d.points).slice(0, 5) }))
    .filter((t) => t.topic && t.points.length > 0)
}
const keyPointsPatch = (v: Topic[]) => ({ key_points: v })

export function KeyPointsEditor({ meeting, view }: { meeting: MeetingDetail; view: React.ReactNode }) {
  const a = meeting.analysis!
  const ed = useSectionEditor<Topic[]>(meeting, 'key_points', keyPointsPatch)
  const [draft, setDraft] = useState<DraftTopic[]>([])
  const update = (next: DraftTopic[]) => {
    setDraft(next)
    ed.schedule(topicsFromDraft(next))
  }
  return (
    <div>
      <EditBar label="key points" editing={ed.editing} edited={ed.edited} onEdit={() => {
        setDraft(toDraft(a.key_points))
        ed.setEditing(true)
      }} onDone={() => void ed.done()} />
      {ed.editing ? (
        <div className="space-y-4">
          {draft.map((d, i) => (
            <fieldset key={i} className="rounded-md border border-border p-3">
              <legend className="px-1 text-caption text-muted">Topic {i + 1}</legend>
              <TextField
                label="Topic"
                value={d.topic}
                maxLength={150}
                onChange={(e) => update(draft.map((x, j) => (j === i ? { ...x, topic: e.target.value } : x)))}
              />
              <label className="mt-2 block text-small font-medium text-text" htmlFor={`kp-${i}`}>
                Points (one per line, up to 5)
              </label>
              <textarea
                id={`kp-${i}`}
                value={d.points}
                rows={4}
                className="mt-1 block w-full rounded-md border border-border-strong px-3 py-2 text-small"
                onChange={(e) => update(draft.map((x, j) => (j === i ? { ...x, points: e.target.value } : x)))}
              />
              <Button variant="ghost" className="mt-2 px-3 py-1" onClick={() => update(draft.filter((_, j) => j !== i))}>
                Remove topic
              </Button>
            </fieldset>
          ))}
          {draft.length < 10 && (
            <Button variant="secondary" className="px-3 py-1" onClick={() => setDraft([...draft, { topic: '', points: '' }])}>
              <span aria-hidden="true">+</span> Add topic
            </Button>
          )}
        </div>
      ) : (
        view
      )}
      <SaveStatus state={ed.state} error={ed.error} />
    </div>
  )
}

const questionsPatch = (v: string[]) => ({ open_questions: v })

export function OpenQuestionsEditor({ meeting, view }: { meeting: MeetingDetail; view: React.ReactNode }) {
  const a = meeting.analysis!
  const ed = useSectionEditor<string[]>(meeting, 'open_questions', questionsPatch)
  const [text, setText] = useState('')
  const id = useId()
  return (
    <div>
      <EditBar label="open questions" editing={ed.editing} edited={ed.edited} onEdit={() => {
        setText(a.open_questions.join('\n'))
        ed.setEditing(true)
      }} onDone={() => void ed.done()} />
      {ed.editing ? (
        <>
          <label htmlFor={id} className="block text-small font-medium text-text">
            Open questions (one per line)
          </label>
          <textarea
            id={id}
            value={text}
            rows={5}
            className="mt-1 block w-full rounded-md border border-border-strong px-3 py-2 text-small"
            onChange={(e) => {
              setText(e.target.value)
              ed.schedule(lines(e.target.value).slice(0, 30).map((q) => q.slice(0, 400)))
            }}
          />
        </>
      ) : (
        view
      )}
      <SaveStatus state={ed.state} error={ed.error} />
    </div>
  )
}

/** Edit / delete controls for one decision (REV-02). */
export function DecisionEditControls({ meetingId, decision }: { meetingId: string; decision: Decision }) {
  const queryClient = useQueryClient()
  const refresh = () => void queryClient.invalidateQueries({ queryKey: ['meeting', meetingId] })
  const [editing, setEditing] = useState(false)
  const [text, setText] = useState(decision.decision_text)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const save = useMutation({
    mutationFn: () => editDecision(meetingId, decision.id, text.trim()),
    onSuccess: () => {
      setEditing(false)
      refresh()
    },
  })
  const remove = useMutation({ mutationFn: () => deleteDecision(meetingId, decision.id), onSuccess: refresh })
  return (
    <div className="flex flex-col gap-2">
      {editing ? (
        <form
          className="flex flex-col gap-2"
          onSubmit={(e) => {
            e.preventDefault()
            if (text.trim()) save.mutate()
          }}
        >
          <TextField label="Decision" value={text} maxLength={400} onChange={(e) => setText(e.target.value)} />
          <div className="flex gap-2">
            <Button type="submit" size="sm" disabled={!text.trim()} loading={save.isPending}>
              Save
            </Button>
            <Button variant="secondary" size="sm" onClick={() => setEditing(false)}>
              Cancel
            </Button>
          </div>
        </form>
      ) : (
        <div className="flex flex-wrap items-center gap-0.5">
          {decision.edited_by_user && <EditedChip />}
          <IconButton
            icon={Pencil}
            label={`Edit decision: ${decision.decision_text}`}
            title="Edit"
            className="text-muted hover:text-text"
            onClick={() => {
              setText(decision.decision_text)
              setEditing(true)
            }}
          />
          <IconButton
            icon={Trash}
            label={`Delete decision: ${decision.decision_text}`}
            title="Delete"
            className="text-muted hover:text-danger"
            onClick={() => setConfirmDelete(true)}
          />
        </div>
      )}
      {(save.error ?? remove.error) && <Alert kind="error">{((save.error ?? remove.error) as Error).message}</Alert>}
      {confirmDelete && (
        <ConfirmDialog
          title="Delete this decision?"
          body="The decision is removed from these notes. This can't be undone."
          confirmLabel="Delete decision"
          busy={remove.isPending}
          onConfirm={() => remove.mutate(undefined, { onSettled: () => setConfirmDelete(false) })}
          onCancel={() => setConfirmDelete(false)}
        />
      )}
    </div>
  )
}

export function AddDecision({ meetingId }: { meetingId: string }) {
  const queryClient = useQueryClient()
  const [text, setText] = useState('')
  const add = useMutation({
    mutationFn: () => createDecision(meetingId, text.trim()),
    onSuccess: () => {
      setText('')
      void queryClient.invalidateQueries({ queryKey: ['meeting', meetingId] })
    },
  })
  return (
    <form
      className="mt-4 flex flex-col gap-2 sm:flex-row sm:items-end"
      onSubmit={(e) => {
        e.preventDefault()
        if (text.trim()) add.mutate()
      }}
    >
      <TextField className="flex-1" label="Add a decision" value={text} maxLength={400} onChange={(e) => setText(e.target.value)} />
      <Button type="submit" variant="secondary" disabled={!text.trim() || add.isPending}>
        Add
      </Button>
      {add.error && <Alert kind="error">{(add.error as Error).message}</Alert>}
    </form>
  )
}
