import { mmss } from '../../lib/dates'

export function Evidence({
  quote,
  segmentIdx,
  startMs,
  onOpen,
  onSeek,
}: {
  quote: string | null
  segmentIdx: number | null
  startMs: number | null
  onOpen: (idx: number) => void
  onSeek?: (ms: number) => void
}) {
  if (!quote) return null
  return (
    <p className="mt-1 text-sm text-slate-600">
      <span className="italic">“{quote}”</span>{' '}
      {segmentIdx !== null && (
        <span className="inline-flex items-center gap-1.5 ml-1">
          {onSeek && startMs !== null && (
            <button
              type="button"
              onClick={() => onSeek(startMs)}
              className="inline-flex items-center rounded bg-indigo-50 px-1.5 py-0.5 font-mono text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
              title={`Play recording at ${mmss(startMs)}`}
              aria-label={`Play recording at ${mmss(startMs)}`}
            >
              ▶ {mmss(startMs)}
            </button>
          )}
          <button
            type="button"
            onClick={() => onOpen(segmentIdx)}
            className="font-mono text-xs text-indigo-700 underline"
            aria-label={`Go to transcript at ${mmss(startMs)}`}
          >
            (transcript)
          </button>
        </span>
      )}
    </p>
  )
}
