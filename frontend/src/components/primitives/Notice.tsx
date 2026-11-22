import type { LucideIcon } from 'lucide-react'
import { CircleAlert, CircleCheck, Info, TriangleAlert } from 'lucide-react'
import type { ReactNode } from 'react'
import { cx } from './cx'
import { Icon } from './Icon'

export type NoticeTone = 'info' | 'success' | 'warning' | 'danger'

const TONE: Record<NoticeTone, { box: string; icon: LucideIcon }> = {
  info: { box: 'bg-sunken text-text', icon: Info },
  success: { box: 'bg-success-bg text-success', icon: CircleCheck },
  warning: { box: 'bg-warning-bg text-warning', icon: TriangleAlert },
  danger: { box: 'bg-danger-bg text-danger', icon: CircleAlert },
}

/** Inline message. Danger notices are announced immediately (role="alert"); others politely. */
export function Notice({
  tone = 'info',
  title,
  children,
  action,
  quiet = false,
  className,
}: {
  tone?: NoticeTone
  title?: ReactNode
  children?: ReactNode
  action?: ReactNode
  /** Quiet: no box, just icon and muted text (for persistent hints like the AI note). */
  quiet?: boolean
  className?: string
}) {
  const t = TONE[tone]
  return (
    <div
      role={tone === 'danger' ? 'alert' : 'status'}
      className={cx(
        'flex items-start gap-2.5 text-small',
        quiet ? 'text-muted' : cx('rounded-md px-3.5 py-3', t.box),
        className,
      )}
    >
      <Icon as={t.icon} size={quiet ? 'sm' : 'md'} className={quiet ? 'mt-0.5' : 'mt-px'} />
      <div className="min-w-0 flex-1">
        {title && <p className="font-semibold">{title}</p>}
        {children && <div className={title ? 'mt-0.5' : undefined}>{children}</div>}
        {action && <div className="mt-2">{action}</div>}
      </div>
    </div>
  )
}

/** Backwards-compatible alias used across the screens until Phase 4 replaces it. */
export function Alert({ kind, children }: { kind: 'error' | 'info'; children: ReactNode }) {
  return <Notice tone={kind === 'error' ? 'danger' : 'info'}>{children}</Notice>
}
