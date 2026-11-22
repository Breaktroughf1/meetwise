import type { LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'
import { cx } from './cx'
import { Icon } from './Icon'

export type ChipTone = 'neutral' | 'accent' | 'success' | 'warning' | 'danger'

const TONE: Record<ChipTone, string> = {
  neutral: 'bg-sunken text-muted',
  accent: 'bg-accent/12 text-accent',
  success: 'bg-success-bg text-success',
  warning: 'bg-warning-bg text-warning',
  danger: 'bg-danger-bg text-danger',
}

/** A state label: always an icon plus text, never colour alone. */
export function Chip({
  tone = 'neutral',
  icon,
  children,
  className,
}: {
  tone?: ChipTone
  /** Required: state is never shown by colour alone. */
  icon: LucideIcon
  children: ReactNode
  className?: string
}) {
  return (
    <span
      className={cx(
        'inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-caption font-medium',
        TONE[tone],
        className,
      )}
    >
      <Icon as={icon} size="sm" />
      {children}
    </span>
  )
}
