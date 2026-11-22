import type { ReactNode } from 'react'
import { cx } from './cx'

/**
 * The signature element: an AI item's source quote hanging off a vertical rule. Solid evidence
 * colour normally; dashed and warm when the item needs review (the item also shows a chip, so the
 * state never rests on colour). The quote is plain text (CLAUDE.md rule 4).
 */
export function Receipt({
  quote,
  source,
  action,
  needsReview = false,
  className,
}: {
  quote: string
  /** e.g. "Priya · 02:31" */
  source?: ReactNode
  /** e.g. a "Show in transcript" link button */
  action?: ReactNode
  needsReview?: boolean
  className?: string
}) {
  return (
    <figure
      className={cx(
        'mt-2 border-l-2 py-0.5 pl-3',
        needsReview ? 'border-dashed border-warning' : 'border-solid border-evidence',
        className,
      )}
    >
      <blockquote className="font-serif text-body text-text italic">
        <p className="before:content-['“'] after:content-['”']">{quote}</p>
      </blockquote>
      {(source || action) && (
        <figcaption className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-caption text-muted">
          {source && <span>{source}</span>}
          {action}
        </figcaption>
      )}
    </figure>
  )
}

/** Link-styled button for receipt actions ("Show in transcript", "Play from 02:31"). */
export function ReceiptAction({ children, onClick, label }: { children: ReactNode; onClick: () => void; label?: string }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      className="relative font-medium text-evidence underline underline-offset-2 before:absolute before:-inset-x-1 before:-inset-y-3 before:content-[''] hover:no-underline"
    >
      {children}
    </button>
  )
}
