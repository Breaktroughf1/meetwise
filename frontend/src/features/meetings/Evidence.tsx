import { mmss } from '../../lib/dates'

export function Evidence({
  quote,
  segmentIdx,
  startMs,
  onOpen,
}: {
  quote: string | null
  segmentIdx: number | null
  startMs: number | null
  onOpen: (idx: number) => void
}) {
  if (!quote) return null
  return (
    <p className="mt-1 text-sm text-slate-600">
      <span className="italic">“{quote}”</span>{' '}
      {segmentIdx !== null && (
        <button
          type="button"
          onClick={() => onOpen(segmentIdx)}
          className="font-mono text-xs text-indigo-700 underline"
          aria-label={`Go to transcript at ${mmss(startMs)}`}
        >
          ({startMs !== null ? mmss(startMs) : 'transcript'})
        </button>
      )}
    </p>
  )
}
