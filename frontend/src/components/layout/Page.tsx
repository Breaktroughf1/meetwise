import { ArrowLeft } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { cx } from '../primitives/cx'
import { Icon } from '../primitives/Icon'

const WIDTH = { reading: 'max-w-3xl', default: 'max-w-5xl', wide: 'max-w-7xl' } as const

/** Page column: one of three widths, centred, with consistent vertical rhythm. */
export function Page({
  width = 'default',
  labelledBy,
  className,
  children,
}: {
  width?: keyof typeof WIDTH
  labelledBy?: string
  className?: string
  children: ReactNode
}) {
  return (
    <section aria-labelledby={labelledBy} className={cx('mx-auto w-full space-y-8', WIDTH[width], className)}>
      {children}
    </section>
  )
}

/** Page header: optional back link, title (h1), meta line and actions. Actions wrap under the
 * title on narrow screens; long titles wrap instead of truncating. */
export function PageHeader({
  title,
  id,
  back,
  meta,
  description,
  actions,
}: {
  title: ReactNode
  id?: string
  back?: { to: string; label: string }
  meta?: ReactNode
  description?: ReactNode
  actions?: ReactNode
}) {
  return (
    <header>
      {back && (
        <Link
          to={back.to}
          className="-ml-1 inline-flex min-h-11 items-center gap-1.5 rounded-sm px-1 text-small font-medium text-muted hover:text-text"
        >
          <Icon as={ArrowLeft} size="sm" />
          {back.label}
        </Link>
      )}
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-4">
        <div className="min-w-0 flex-[1_1_24rem]">
          <h1 id={id} className="text-title font-semibold [overflow-wrap:anywhere] sm:text-display">
            {title}
          </h1>
          {meta && <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1.5 text-small text-muted">{meta}</div>}
          {description && <p className="mt-2 max-w-prose text-small text-muted">{description}</p>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
    </header>
  )
}
