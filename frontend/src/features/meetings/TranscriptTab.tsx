import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useRef, useState } from 'react'
import { EditedChip } from '../../components/badges'
import { Spinner } from '../../components/Spinner'
import { Alert, Button, Checkbox, TextField } from '../../components/ui'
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
      className="mt-3 rounded-md border border-border bg-sunken p-3"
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
        <Button type="submit" disabled={save.isPending}>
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

  if (isLoading) return <Spinner label="Loading transcript" />
  if (error) return <Alert kind="error">{(error as Error).message}</Alert>
  const anyEdited = data?.segments.some((s) => s.edited) ?? false
  const emptyEdit = Object.values(draft).some((t) => !t.trim())
  const labels = [...new Set((data?.segments ?? []).map((s) => s.speaker_label).filter((l): l is string => !!l))]

  return (
    <div>
      <div className="flex flex-wrap items-center gap-3">
        <label htmlFor="transcript-search" className="text-small font-medium">
          Search transcript
        </label>
        <input
          id="transcript-search"
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          className="w-64 max-w-full rounded-md border border-border-strong px-3 py-1.5 text-small"
        />
        {query.trim() && (
          <span className="text-small text-muted" role="status">
            {matches} {matches === 1 ? 'match' : 'matches'}
          </span>
        )}
        <div className="ml-auto flex flex-wrap items-center gap-3">
          {anyEdited && !editing && (
            <Checkbox
              label="View original"
              checked={showOriginal}
              onChange={(e) => setShowOriginal(e.target.checked)}
            />
          )}
          {readOnly ? null : editing ? (
            <>
              <Button onClick={() => save.mutate()} disabled={save.isPending || emptyEdit}>
                {save.isPending ? 'Saving…' : 'Save changes'}
              </Button>
              <Button variant="secondary" onClick={() => setEditing(false)}>
                Cancel
              </Button>
            </>
          ) : (
            <>
            {labels.length > 0 && (
              <Button variant="secondary" onClick={() => setRenaming((v) => !v)} aria-expanded={renaming}>
                Rename speakers
              </Button>
            )}
            <Button
              variant="secondary"
              onClick={() => {
                setDraft({})
                setShowOriginal(false)
                setEditing(true)
              }}
            >
              <span aria-hidden="true">✎</span> Edit transcript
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
      <ol className="mt-4 space-y-2" aria-label="Transcript">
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
              className={`grid grid-cols-[5rem_1fr] gap-2 rounded-md p-2 text-small transition-all ${
                flash === s.idx
                  ? 'bg-warning-bg ring-2 ring-warning'
                  : isPlayingThis
                  ? 'bg-accent/10 border-l-4 border-accent pl-3 shadow-1'
                  : 'hover:bg-sunken'
              }`}
            >
              {onSeek && s.start_ms !== null && s.start_ms !== undefined ? (
                <button
                  type="button"
                  onClick={() => onSeek(s.start_ms!)}
                  title="Play from this timestamp"
                  aria-label={`Play from ${mmss(s.start_ms)}`}
                  className="font-mono text-caption font-semibold text-accent hover:text-accent hover:underline text-left"
                >
                  ▶ {mmss(s.start_ms)}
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
                  className="mt-1 block w-full rounded-md border border-border-strong px-2 py-1 text-small"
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
