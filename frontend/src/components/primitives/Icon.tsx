import type { LucideIcon, LucideProps } from 'lucide-react'
import { cx } from './cx'

/** One icon style everywhere: Lucide, 1.75 stroke, hidden from assistive tech (the control or
 * text next to it carries the meaning). */
export const ICON_STROKE = 1.75

export type IconSize = 'sm' | 'md' | 'lg'
const SIZE: Record<IconSize, string> = { sm: 'size-4', md: 'size-4.5', lg: 'size-6' }

export function Icon({
  as: Glyph,
  size = 'md',
  className,
  ...props
}: { as: LucideIcon; size?: IconSize } & Omit<LucideProps, 'size' | 'ref'>) {
  return <Glyph aria-hidden="true" focusable="false" strokeWidth={ICON_STROKE} className={cx(SIZE[size], 'shrink-0', className)} {...props} />
}
