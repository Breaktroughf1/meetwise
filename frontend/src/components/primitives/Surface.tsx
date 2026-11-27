import type { ElementType, ReactNode } from 'react'
import { cx } from './cx'

/** Raised surface for grouped content. Use sparingly: structure comes from type and space first. */
export function Card({
  as: Tag = 'div',
  padding = 'md',
  className,
  children,
  ...props
}: {
  as?: ElementType
  padding?: 'none' | 'sm' | 'md'
  className?: string
  children: ReactNode
} & Record<string, unknown>) {
  const pad = { none: '', sm: 'p-4', md: 'p-4 sm:p-6' }[padding]
  return (
    <Tag className={cx('rounded-lg bg-surface shadow-1', pad, className)} {...props}>
      {children}
    </Tag>
  )
}

/** Section heading row: title (+ optional count and description) with actions on the right. */
export function SectionHeader({
  title,
  id,
  level = 2,
  count,
  description,
  actions,
  size = 'title',
  className,
}: {
  title: ReactNode
  id?: string
  level?: 2 | 3
  count?: number
  description?: ReactNode
  actions?: ReactNode
  size?: 'title' | 'heading'
  className?: string
}) {
  const H = level === 2 ? 'h2' : 'h3'
  return (
    <div className={cx('flex flex-wrap items-start justify-between gap-x-4 gap-y-2', className)}>
      <div className="min-w-0">
        <H id={id} className={cx(size === 'title' ? 'text-title' : 'text-heading', 'font-semibold text-text')}>
          {title}
          {count !== undefined && <span className="ml-2 font-normal text-muted tabular-nums">{count}</span>}
        </H>
        {description && <p className="mt-1 text-small text-muted">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}
