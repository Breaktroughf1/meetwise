import { Link } from 'react-router'

/** Logo: a square with the receipt rule inside, plus the wordmark. */
export function BrandMark({ to = '/', className }: { to?: string; className?: string }) {
  return (
    <Link to={to} className={`inline-flex min-h-11 items-center gap-2 rounded-sm text-heading font-semibold text-text ${className ?? ''}`}>
      <span aria-hidden="true" className="relative size-6 rounded-sm bg-accent">
        <span className="absolute inset-y-1.5 left-2 border-l-2 border-on-accent" />
      </span>
      MeetWise
    </Link>
  )
}
