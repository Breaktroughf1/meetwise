import { useQuery } from '@tanstack/react-query'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Spinner } from '../../components/Spinner'
import { Alert } from '../../components/ui'
import { getTranscript } from '../../lib/api'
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
          <mark key={k} className="rounded bg-yellow-200 px-0.5">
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

export function TranscriptTab({ meetingId, focus }: { meetingId: string; focus: TranscriptFocus }) {
  const { data, isLoading, error } = useQuery({
    queryKey: ['transcript', meetingId],
    queryFn: () => getTranscript(meetingId),
  })
  const [query, setQuery] = useState('')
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

  return (
    <div>
      <div className="flex flex-wrap items-center gap-3">
        <label htmlFor="transcript-search" className="text-sm font-medium">
          Search transcript
        </label>
        <input
          id="transcript-search"
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          className="w-64 max-w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
        />
        {query.trim() && (
          <span className="text-sm text-slate-600" role="status">
            {matches} {matches === 1 ? 'match' : 'matches'}
          </span>
        )}
      </div>
      <ol className="mt-4 space-y-2" aria-label="Transcript">
        {data?.segments.map((s) => (
          <li
            key={s.idx}
            id={`segment-${s.idx}`}
            ref={(el) => {
              if (el) refs.current.set(s.idx, el)
            }}
            tabIndex={-1}
            className={`grid grid-cols-[4rem_1fr] gap-2 rounded-md p-2 text-sm transition-colors ${
              flash === s.idx ? 'bg-yellow-100 ring-2 ring-yellow-400' : ''
            }`}
          >
            <span className="font-mono text-xs text-slate-500">{mmss(s.start_ms)}</span>
            <p>
              {s.speaker && <span className="font-semibold">{s.speaker}: </span>}
              <Highlighted text={s.text} query={query.trim()} />
            </p>
          </li>
        ))}
      </ol>
    </div>
  )
}
