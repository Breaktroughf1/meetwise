import type { LucideIcon } from 'lucide-react'
import { Ellipsis } from 'lucide-react'
import type { KeyboardEvent as ReactKeyboardEvent } from 'react'
import { useEffect, useId, useRef, useState } from 'react'
import { buttonClasses, type ButtonVariant } from './Button'
import { cx } from './cx'
import { Icon } from './Icon'

export type MenuItem = {
  label: string
  icon?: LucideIcon
  onSelect: () => void
  tone?: 'default' | 'danger'
  disabled?: boolean
  /** Draw a divider above this item (e.g. to set destructive actions apart). */
  separated?: boolean
}

/**
 * Action menu (WAI-ARIA menu button): Enter/Space/ArrowDown open it on the first item, arrows and
 * Home/End move, Escape or Tab closes and returns focus, a click outside closes it.
 * It grows from its trigger with the snappy spring.
 */
export function Menu({
  label,
  items,
  icon = Ellipsis,
  triggerText,
  triggerVariant = 'ghost',
  align = 'end',
  className,
}: {
  /** Accessible name of the trigger (and the menu). */
  label: string
  items: MenuItem[]
  icon?: LucideIcon
  /** Visible trigger text; without it the trigger is a 44 px icon button. */
  triggerText?: string
  triggerVariant?: ButtonVariant
  align?: 'start' | 'end'
  className?: string
}) {
  const [open, setOpen] = useState(false)
  const id = useId()
  const wrap = useRef<HTMLDivElement>(null)
  const trigger = useRef<HTMLButtonElement>(null)
  const itemRefs = useRef<(HTMLButtonElement | null)[]>([])
  const enabled = items.map((it, i) => (it.disabled ? -1 : i)).filter((i) => i >= 0)

  useEffect(() => {
    if (!open) return
    const onDown = (e: PointerEvent) => {
      if (!wrap.current?.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('pointerdown', onDown)
    return () => document.removeEventListener('pointerdown', onDown)
  }, [open])

  function openAt(index: number) {
    setOpen(true)
    requestAnimationFrame(() => itemRefs.current[index]?.focus())
  }
  function close(returnFocus = true) {
    setOpen(false)
    if (returnFocus) trigger.current?.focus()
  }
  function move(e: ReactKeyboardEvent) {
    const current = itemRefs.current.findIndex((el) => el === document.activeElement)
    const pos = enabled.indexOf(current)
    let next: number | undefined
    if (e.key === 'ArrowDown') next = enabled[(pos + 1) % enabled.length]
    else if (e.key === 'ArrowUp') next = enabled[(pos - 1 + enabled.length) % enabled.length]
    else if (e.key === 'Home') next = enabled[0]
    else if (e.key === 'End') next = enabled[enabled.length - 1]
    else if (e.key === 'Escape') {
      e.preventDefault()
      close()
      return
    } else if (e.key === 'Tab') {
      close(false)
      return
    }
    if (next !== undefined) {
      e.preventDefault()
      itemRefs.current[next]?.focus()
    }
  }

  return (
    <div ref={wrap} className={cx('relative inline-flex', className)}>
      <button
        ref={trigger}
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? `${id}-menu` : undefined}
        aria-label={triggerText ? undefined : label}
        title={triggerText ? undefined : label}
        onClick={() => (open ? close(false) : openAt(enabled[0] ?? 0))}
        onKeyDown={(e) => {
          if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
            e.preventDefault()
            openAt(e.key === 'ArrowDown' ? (enabled[0] ?? 0) : (enabled[enabled.length - 1] ?? 0))
          }
        }}
        className={buttonClasses(triggerVariant, 'md', triggerText ? undefined : 'w-11 px-0')}
      >
        <Icon as={icon} />
        {triggerText}
      </button>
      {open && (
        <div
          id={`${id}-menu`}
          role="menu"
          aria-label={label}
          onKeyDown={move}
          className={cx(
            'absolute top-full z-(--mw-z-menu) mt-1 min-w-56 rounded-md bg-surface p-1 shadow-2',
            'origin-top transition-[opacity,transform] duration-(--mw-duration-snappy) ease-spring-snappy',
            'starting:scale-95 starting:opacity-0',
            align === 'end' ? 'right-0 origin-top-right' : 'left-0 origin-top-left',
          )}
        >
          {items.map((it, i) => (
            <div key={it.label}>
              {it.separated && <div role="separator" className="my-1 border-t border-border" />}
              <button
                ref={(el) => {
                  itemRefs.current[i] = el
                }}
                type="button"
                role="menuitem"
                tabIndex={-1}
                disabled={it.disabled}
                onClick={() => {
                  close()
                  it.onSelect()
                }}
                className={cx(
                  'flex min-h-11 w-full items-center gap-3 rounded-sm px-3 text-left text-small font-medium',
                  'focus-visible:outline-offset-0 disabled:cursor-not-allowed disabled:opacity-55',
                  it.tone === 'danger' ? 'text-danger hover:bg-danger-bg focus:bg-danger-bg' : 'text-text hover:bg-sunken focus:bg-sunken',
                )}
              >
                {it.icon && <Icon as={it.icon} />}
                {it.label}
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
