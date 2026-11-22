import { useRef, type KeyboardEvent, type ReactNode } from 'react'
import { cx } from './primitives/cx'

export type TabDef = { id: string; label: string }

/** Tabs (WAI-ARIA): arrow keys / Home / End move and select; one tab stop. Segmented look. */
export function Tabs({
  tabs,
  active,
  onChange,
  children,
  label,
}: {
  tabs: TabDef[]
  active: string
  onChange: (id: string) => void
  children: ReactNode
  label: string
}) {
  const refs = useRef(new Map<string, HTMLButtonElement>())

  function onKeyDown(e: KeyboardEvent) {
    const i = tabs.findIndex((t) => t.id === active)
    const next =
      e.key === 'ArrowRight'
        ? tabs[(i + 1) % tabs.length]
        : e.key === 'ArrowLeft'
          ? tabs[(i - 1 + tabs.length) % tabs.length]
          : e.key === 'Home'
            ? tabs[0]
            : e.key === 'End'
              ? tabs[tabs.length - 1]
              : null
    if (next) {
      e.preventDefault()
      onChange(next.id)
      refs.current.get(next.id)?.focus()
    }
  }

  return (
    <div>
      <div role="tablist" aria-label={label} className="inline-flex gap-1 rounded-md bg-sunken p-1" onKeyDown={onKeyDown}>
        {tabs.map((t) => (
          <button
            key={t.id}
            ref={(el) => {
              if (el) refs.current.set(t.id, el)
            }}
            role="tab"
            type="button"
            id={`tab-${t.id}`}
            aria-selected={active === t.id}
            aria-controls={`panel-${t.id}`}
            tabIndex={active === t.id ? 0 : -1}
            onClick={() => onChange(t.id)}
            className={cx(
              'min-h-11 rounded-sm px-4 text-small font-medium',
              'transition-[background-color,color,box-shadow] duration-(--mw-duration-snappy) ease-spring-snappy',
              active === t.id ? 'bg-surface text-text shadow-1' : 'text-muted hover:text-text',
            )}
          >
            {t.label}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`panel-${active}`} aria-labelledby={`tab-${active}`} className="pt-6">
        {children}
      </div>
    </div>
  )
}
