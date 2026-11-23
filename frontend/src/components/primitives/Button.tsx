import type { LucideIcon } from 'lucide-react'
import { LoaderCircle } from 'lucide-react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'
import { forwardRef } from 'react'
import { cx } from './cx'
import { Icon } from './Icon'

export type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'danger-quiet'
export type ButtonSize = 'md' | 'sm'

const VARIANT: Record<ButtonVariant, string> = {
  primary: 'bg-accent text-on-accent hover:bg-accent-hover',
  secondary: 'border border-border-strong bg-surface text-text hover:bg-sunken',
  ghost: 'text-text hover:bg-sunken',
  danger: 'bg-danger text-surface hover:bg-danger/90',
  'danger-quiet': 'text-danger hover:bg-danger-bg',
}
// sm is 36 px tall but keeps a 44 px hit area through the ::before overlay.
const SIZE: Record<ButtonSize, string> = {
  md: 'min-h-11 px-4 gap-2',
  sm: "min-h-9 px-3 gap-1.5 before:absolute before:-inset-y-1 before:inset-x-0 before:content-['']",
}

export function buttonClasses(variant: ButtonVariant = 'primary', size: ButtonSize = 'md', className?: string) {
  return cx(
    'relative inline-flex select-none items-center justify-center whitespace-nowrap rounded-md text-small font-medium',
    'transition-[transform,background-color,color] duration-(--mw-duration-press) ease-press',
    'active:scale-(--mw-scale-press) disabled:cursor-not-allowed disabled:opacity-55 disabled:active:scale-100',
    VARIANT[variant],
    SIZE[size],
    className,
  )
}

export type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant
  size?: ButtonSize
  icon?: LucideIcon
  /** Shows a spinner and marks the button busy; the label stays so the width doesn't jump. */
  loading?: boolean
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = 'primary', size = 'md', icon, loading = false, className, type = 'button', children, disabled, ...props },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      className={buttonClasses(variant, size, className)}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...props}
    >
      {loading ? (
        <Icon as={LoaderCircle} size={size === 'sm' ? 'sm' : 'md'} className="motion-safe:animate-spin" />
      ) : (
        icon && <Icon as={icon} size={size === 'sm' ? 'sm' : 'md'} />
      )}
      {children}
    </button>
  )
})

export type IconButtonProps = Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'children'> & {
  /** Accessible name; also shown as the native tooltip. */
  label: string
  icon: LucideIcon
  variant?: ButtonVariant
  children?: ReactNode
}

/** Square 44 px button with an icon only. Always has an accessible name. */
export const IconButton = forwardRef<HTMLButtonElement, IconButtonProps>(function IconButton(
  { label, icon, variant = 'ghost', className, type = 'button', title, ...props },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      aria-label={label}
      title={title ?? label}
      className={buttonClasses(variant, 'md', cx('w-11 px-0', className))}
      {...props}
    >
      <Icon as={icon} />
    </button>
  )
})
