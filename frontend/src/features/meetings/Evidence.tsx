import { Play } from 'lucide-react'
import { Icon, Receipt, ReceiptAction } from '../../components/ui'
import { mmss } from '../../lib/dates'

/** The receipt under an AI item: its source quote, with ways to check it in the transcript or the
 * recording. Dashed when the item still needs review. Plain text only (CLAUDE.md rule 4). */
export function Evidence({
  quote,
  segmentIdx,
  startMs,
  onOpen,
  onSeek,
  needsReview = false,
}: {
  quote: string | null
  segmentIdx: number | null
  startMs: number | null
  onOpen: (idx: number) => void
  onSeek?: ((ms: number) => void) | undefined
  needsReview?: boolean
}) {
  if (!quote) return null
  const at = startMs !== null ? mmss(startMs) : null
  return (
    <Receipt
      quote={quote}
      needsReview={needsReview}
      source={at ?? undefined}
      action={
        segmentIdx !== null && (
          <>
            {onSeek && startMs !== null && (
              <ReceiptAction onClick={() => onSeek(startMs)} label={`Play recording at ${at}`}>
                <span className="inline-flex items-center gap-1">
                  <Icon as={Play} size="sm" />
                  Play from {at}
                </span>
              </ReceiptAction>
            )}
            <ReceiptAction onClick={() => onOpen(segmentIdx)} label={`Go to transcript at ${at ?? 'this line'}`}>
              Show in transcript
            </ReceiptAction>
          </>
        )
      }
    />
  )
}
