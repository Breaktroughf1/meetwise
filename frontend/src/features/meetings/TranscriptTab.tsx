import { Check, Pencil, Play, UserPen } from 'lucide-react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useRef, useState } from 'react'
import { EditedChip } from '../../components/badges'
import { Alert, Button, Checkbox, Icon, LoadingRegion, Skeleton, TextField, controlClasses, cx } from '../../components/ui'
import { editTranscript, getTranscript, updateMeeting } from '../../lib/api'
import { mmss } from '../../lib/dates'

function Highlighted({ text, query }: { text: string; query: string }) {
  if (!query) return <>{text}</>
  const lower = text.toLowerCase()
  const q = query.toLowerCase()
  const parts: { s: string; hit: boolean }[] = []
  let i = 0
  while (i < text.length) {
    const at = lower.indexOf(q, i)
    if (at < 0) {
      parts.push({ s: text.slice(i), hit: false })
      break
    }
    if (at > i) parts.push({ s: text.slice(i, at), hit: false })
    parts.push({ s: text.slice(at, at + q.length), hit: true })
    i = at + q.length
  }
  return (
    <>
      {parts.map((p, k) =>
        p.hit ? (
          <mark key={k} className="rounded-sm bg-warning-bg px-0.5">
            {p.s}
          </mark>
        ) : (
          <span key={k}>{p.s}</span>
        ),
      )}
    </>
  )
}

export type TranscriptFocus = { idx: number; nonce: number } | null

/** STT-04: name the speaker labels ("Speaker A" → "Ravi"). An empty field keeps the label. */
function RenameSpeakers({
  meetingId,
  labels,
  current,
  onDone,
}: {
  meetingId: string
  labels: string[]
  current: Record<string, string>
  onDone: () => void
}) {
  const queryClient = useQueryClient()
  const [names, setNames] = useState<Record<string, string>>(() =>
    Object.fromEntries(labels.map((l) => [l, current[l] ?? ''])),
  )
  const save = useMutation({
    mutationFn: () => updateMeeting(meetingId, { speaker_names: names }),
    onSuccess: (meeting) => {
      queryClient.setQueryData(['meeting', meetingId], meeting)
      void queryClient.invalidateQueries({ queryKey: ['transcript', meetingId] })
      onDone()
    },
  })
  return (
    <form
      aria-label="Rename speakers"
      className="mt-4 rounded-md bg-sunken p-4"
      onSubmit={(e) => {
        e.preventDefault()
        save.mutate()
      }}
    >
      <p className="text-small text-text">
        Names are shown in the transcript and used the next time the notes are regenerated.
      </p>
      <div className="mt-2 grid gap-3 sm:grid-cols-2">
        {labels.map((label) => (
          <TextField
            key={label}
            label={`Name for ${label}`}
            value={names[label] ?? ''}
            maxLength={60}
            onChange={(e) => setNames({ ...names, [label]: e.target.value })}
          />
        ))}
      </div>
      <div className="mt-3 flex gap-2">
        <Button type="submit" loading={save.isPending}>
          Save names
        </Button>
        <Button variant="secondary" onClick={onDone}>
          Cancel
        </Button>
      </div>
      {save.error && <Alert kind="error">{(save.error as Error).message}</Alert>}
    </form>
  )
}

export function TranscriptTab({
  meetingId,
  focus,
  speakerNames = {},
  readOnly = false,
  currentTimeMs,
  onSeek,
}: {
  meetingId: string
  focus: TranscriptFocus
  speakerNames?: Record<string, string>
  readOnly?: boolean
  currentTimeMs?: number
  onSeek?: (ms: number) => void
}) {
  const { data, isLoading, error } = useQuery({
    queryKey: ['transcript', meetingId],
    queryFn: () => getTranscript(meetingId),
  })
  const queryClient = useQueryClient()
  const [query, setQuery] = useState('')
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState<Record<number, string>>({})
  const [showOriginal, setShowOriginal] = useState(false)
  const [renaming, setRenaming] = useState(false)
  const save = useMutation({
    mutationFn: () => {
      const changed = (data?.segments ?? [])
        .filter((s) => draft[s.idx] !== undefined && draft[s.idx]!.trim() && draft[s.idx]!.trim() !== s.text)
        .map((s) => ({ idx: s.idx, text: draft[s.idx]!.trim() }))
      return changed.length ? editTranscript(meetingId, changed) : Promise.resolve(null)
    },
    onSuccess: (result) => {
      if (result) {
        queryClient.setQueryData(['transcript', meetingId], result)
        // Evidence is re-checked after edits (REV-05): refresh the review flags on the notes.
        void queryClient.invalidateQueries({ queryKey: ['meeting', meetingId] })
      }
      setEditing(false)
    },
  })
  const refs = useRef(new Map<number, HTMLLIElement>())
  const flash = focus?.idx ?? null

  useEffect(() => {
    if (!focus || !data) return
    const el = refs.current.get(focus.idx)
    el?.scrollIntoView?.({ behavior: 'smooth', block: 'center' })
    el?.focus()
  }, [focus, data])

  const matches = useMemo(
    () =>
      query.trim()
        ? (data?.segments ?? []).filter((s) => s.text.toLowerCase().includes(query.trim().toLowerCase())).length
        : 0,
    [data, query],
  )

  if (isLoading)
    return (
      <LoadingRegion label="Loading transcript" className="space-y-4">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className="space-y-1.5">
            <Skeleton className="h-3 w-24" />
            <Skeleton className="h-3 w-full" />
            <Skeleton className="h-3 w-4/5" />
          </div>
        ))}
      </LoadingRegion>
    )
  if (error) return <Alert kind="error">{(error as Error).message}</Alert>
  const anyEdited = data?.segments.some((s) => s.edited) ?? false
  const emptyEdit = Object.values(draft).some((t) => !t.trim())
  const timed = (data?.segments ?? []).some((s) => s.start_ms !== null && s.start_ms !== undefined)
  const labels = [...new Set((data?.segments ?? []).map((s) => s.speaker_label).filter((l): l is string => !!l))]

  return (
    <div>
      <div className="flex flex-wrap items-end gap-x-3 gap-y-2">
        <TextField
          id="transcript-search"
          type="search"
          label="Search transcript"
          className="w-full max-w-xs"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        {query.trim() && (
          <span className="pb-3 text-small text-muted" role="status">
            {matches} {matches === 1 ? 'match' : 'matches'}
          </span>
        )}
        <div className="ml-auto flex flex-wrap items-center gap-2">
          {anyEdited && !editing && (
            <Checkbox
              label="View original"
              checked={showOriginal}
              onChange={(e) => setShowOriginal(e.target.checked)}
            />
          )}
          {readOnly ? null : editing ? (
            <>
              <Button size="sm" icon={Check} onClick={() => save.mutate()} disabled={emptyEdit} loading={save.isPending}>
                {save.isPending ? 'Saving…' : 'Save changes'}
              </Button>
              <Button size="sm" variant="secondary" onClick={() => setEditing(false)}>
                Cancel
              </Button>
            </>
          ) : (
            <>
            {labels.length > 0 && (
              <Button size="sm" variant="secondary" icon={UserPen} onClick={() => setRenaming((v) => !v)} aria-expanded={renaming}>
                Rename speakers
              </Button>
            )}
            <Button
              size="sm"
              variant="secondary"
              icon={Pencil}
              onClick={() => {
                setDraft({})
                setShowOriginal(false)
                setEditing(true)
              }}
            >
              Edit transcript
            </Button>
            </>
          )}
        </div>
      </div>
      {renaming && !editing && (
        <RenameSpeakers meetingId={meetingId} labels={labels} current={speakerNames} onDone={() => setRenaming(false)} />
      )}
      {editing && (
        <p className="mt-2 text-small text-muted">
          The original transcript is kept. Notes whose quotes no longer match are marked Needs review.
        </p>
      )}
      {emptyEdit && editing && <Alert kind="error">A segment can't be empty.</Alert>}
      {save.error && <Alert kind="error">{(save.error as Error).message}</Alert>}
      <ol className="mt-5 space-y-1" aria-label="Transcript">
        {data?.segments.map((s) => {
          const isPlayingThis =
            currentTimeMs !== undefined &&
            s.start_ms !== null &&
            s.start_ms !== undefined &&
            currentTimeMs >= s.start_ms &&
            (s.end_ms ? currentTimeMs <= s.end_ms : currentTimeMs < s.start_ms + 5000)

          return (
            <li
              key={s.idx}
              id={`segment-${s.idx}`}
              ref={(el) => {
                if (el) refs.current.set(s.idx, el)
              }}
              tabIndex={-1}
              data-highlighted={flash === s.idx || undefined}
              className={cx(
                'rounded-md px-2.5 py-2 text-small transition-[background-color,box-shadow] duration-(--mw-duration-smooth) ease-spring-smooth',
                timed && 'grid grid-cols-[4.5rem_minmax(0,1fr)] gap-2',
                flash === s.idx
                  ? 'bg-evidence/12 shadow-[inset_3px_0_0_var(--mw-evidence)]'
                  : isPlayingThis
                    ? 'bg-accent/10 shadow-[inset_3px_0_0_var(--mw-accent)]'
                    : 'hover:bg-sunken',
              )}
            >
              {!timed ? null : onSeek && s.start_ms !== null && s.start_ms !== undefined ? (
                <button
                  type="button"
                  onClick={() => onSeek(s.start_ms!)}
                  title="Play from this timestamp"
                  aria-label={`Play from ${mmss(s.start_ms)}`}
                  className="relative inline-flex h-fit items-center gap-1 text-left font-mono text-caption font-semibold text-accent before:absolute before:-inset-2 before:content-[''] hover:underline"
                >
                  <Icon as={Play} size="sm" />
                  {mmss(s.start_ms)}
                </button>
              ) : (
                <span className="font-mono text-caption text-muted">{mmss(s.start_ms)}</span>
              )}
            {editing ? (
              <div>
                <label htmlFor={`seg-edit-${s.idx}`} className="text-caption font-semibold text-text">
                  {s.speaker ?? 'Unknown speaker'} at {mmss(s.start_ms)}
                </label>
                <textarea
                  id={`seg-edit-${s.idx}`}
                  value={draft[s.idx] ?? s.text}
                  maxLength={5000}
                  rows={Math.min(6, Math.max(2, Math.ceil(s.text.length / 90)))}
                  onChange={(e) => setDraft({ ...draft, [s.idx]: e.target.value })}
                  className={cx(controlClasses, 'mt-1 py-2 text-small')}
                />
              </div>
            ) : (
              <p>
                {s.speaker && <span className="font-semibold">{s.speaker}: </span>}
                <Highlighted text={showOriginal ? s.original_text : s.text} query={query.trim()} />
                {s.edited && !showOriginal && (
                  <span className="ml-2 align-middle">
                    <EditedChip />
                  </span>
                )}
              </p>
            )}
          </li>
        )
      })}
      </ol>
    </div>
  )
}
