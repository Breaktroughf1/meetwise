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
    <p className="mt-1 text-small text-muted">
      <span className="italic">“{quote}”</span>{' '}
      {segmentIdx !== null && (
        <span className="inline-flex items-center gap-1.5 ml-1">
          {onSeek && startMs !== null && (
            <button
              type="button"
              onClick={() => onSeek(startMs)}
              className="inline-flex items-center rounded-sm bg-accent/10 px-1.5 py-0.5 font-mono text-caption font-semibold text-accent hover:bg-accent/10"
              title={`Play recording at ${mmss(startMs)}`}
              aria-label={`Play recording at ${mmss(startMs)}`}
            >
              ▶ {mmss(startMs)}
            </button>
          )}
          <button
            type="button"
            onClick={() => onOpen(segmentIdx)}
            className="font-mono text-caption text-accent underline"
            aria-label={`Go to transcript at ${mmss(startMs)}`}
          >
            (transcript)
          </button>
        </span>
      )}
    </p>
  )
}
