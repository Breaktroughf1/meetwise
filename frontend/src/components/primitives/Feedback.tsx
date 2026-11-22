import type { LucideIcon } from 'lucide-react'
import { CircleCheck, LoaderCircle } from 'lucide-react'
import type { ReactNode } from 'react'
import { cx } from './cx'
import { Icon } from './Icon'

/** Empty state: what this place is for and the one thing to do next. */
export function EmptyState({
  icon,
  title,
  titleAs: Title = 'p',
  children,
  action,
  className,
}: {
  icon?: LucideIcon
  title: ReactNode
  /** Use a heading element when the empty state is the page's main content. */
  titleAs?: 'p' | 'h1' | 'h2' | 'h3'
  children?: ReactNode
  action?: ReactNode
  className?: string
}) {
  return (
    <div className={cx('rounded-lg border border-dashed border-border-strong px-6 py-10 text-center', className)}>
      {icon && (
        <span className="mx-auto mb-3 flex size-11 items-center justify-center rounded-full bg-sunken text-muted">
          <Icon as={icon} />
        </span>
      )}
      <Title className="text-heading font-semibold text-text">{title}</Title>
      {children && <div className="mx-auto mt-1 max-w-prose text-small text-muted">{children}</div>}
      {action && <div className="mt-5 flex justify-center">{action}</div>}
    </div>
  )
}

/** A placeholder block matching the shape of the content that is loading. Decorative. */
export function Skeleton({ className }: { className?: string }) {
  return <span aria-hidden="true" className={cx('block rounded-sm bg-sunken motion-safe:animate-pulse', className)} />
}

/** Wraps skeletons so assistive tech hears one "Loading …" instead of nothing. */
export function LoadingRegion({ label, children, className }: { label: string; children: ReactNode; className?: string }) {
  return (
    <div role="status" aria-busy="true" className={className}>
      <span className="sr-only">{label}…</span>
      {children}
    </div>
  )
}

/** Small spinner with a visible label, for waits whose shape is unknown. */
export function Spinner({ label = 'Loading', className }: { label?: string; className?: string }) {
  return (
    <div role="status" className={cx('flex items-center justify-center gap-2 p-8 text-small text-muted', className)}>
      <Icon as={LoaderCircle} className="motion-safe:animate-spin" />
      <span>{label}…</span>
    </div>
  )
}

/** Labelled progress bar (native <progress>, styled). */
export function Progress({
  value,
  max = 100,
  label,
  tone = 'accent',
  className,
}: {
  value: number
  max?: number
  label: string
  tone?: 'accent' | 'success'
  className?: string
}) {
  return (
    <progress
      value={value}
      max={max}
      aria-label={label}
      className={cx(
        'block h-2 w-full appearance-none overflow-hidden rounded-full bg-sunken',
        '[&::-webkit-progress-bar]:bg-sunken [&::-webkit-progress-value]:rounded-full',
        tone === 'success'
          ? '[&::-moz-progress-bar]:bg-success [&::-webkit-progress-value]:bg-success'
          : '[&::-moz-progress-bar]:bg-accent [&::-webkit-progress-value]:bg-accent',
        className,
      )}
    />
  )
}

/**
 * Explains a disabled primary action (FSD: some submits stay disabled until the form is valid):
 * lists what is still missing, so the button is never a dead end. Link it from the button with
 * aria-describedby={id}.
 */
export function RequirementHint({ id, missing, className }: { id: string; missing: string[]; className?: string }) {
  if (missing.length === 0) return null
  const list =
    missing.length === 1 ? missing[0] : `${missing.slice(0, -1).join(', ')} and ${missing[missing.length - 1]}`
  return (
    <p id={id} className={cx('mt-2 text-small text-muted', className)}>
      To continue, {list}.
    </p>
  )
}

/** Inline success confirmation ("Saved", "Downloaded"): icon plus text, announced politely. */
export function SuccessText({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <p role="status" className={cx('inline-flex items-center gap-1.5 text-small font-medium text-success', className)}>
      <Icon as={CircleCheck} size="sm" />
      {children}
    </p>
  )
}
