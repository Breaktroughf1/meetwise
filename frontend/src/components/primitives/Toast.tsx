import { CircleAlert, CircleCheck, Info, X } from 'lucide-react'
import type { ReactNode } from 'react'
import { createContext, useCallback, useContext, useMemo, useRef, useState } from 'react'
import { cx } from './cx'
import { Icon } from './Icon'

type Tone = 'info' | 'success' | 'danger'
type ToastItem = { id: number; tone: Tone; message: ReactNode; action?: { label: string; onClick: () => void } }
type ToastApi = (t: Omit<ToastItem, 'id'>) => void

const ToastContext = createContext<ToastApi>(() => {})

/** Show a brief confirmation ("Saved", "Link copied"). Errors that need action belong inline. */
export function useToast(): ToastApi {
  return useContext(ToastContext)
}

const ICON = { info: Info, success: CircleCheck, danger: CircleAlert }
const DURATION_MS = 5000

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([])
  const next = useRef(1)
  const timers = useRef(new Map<number, number>())

  const dismiss = useCallback((id: number) => {
    window.clearTimeout(timers.current.get(id))
    timers.current.delete(id)
    setItems((all) => all.filter((t) => t.id !== id))
  }, [])
  const schedule = useCallback(
    (id: number) => timers.current.set(id, window.setTimeout(() => dismiss(id), DURATION_MS)),
    [dismiss],
  )
  const show = useCallback<ToastApi>(
    (t) => {
      const id = next.current++
      setItems((all) => [...all.slice(-2), { ...t, id }]) // at most 3 on screen
      if (!t.action) schedule(id)
    },
    [schedule],
  )
  const api = useMemo(() => show, [show])

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div
        role="status"
        aria-live="polite"
        className="pointer-events-none fixed inset-x-0 bottom-[calc(var(--spacing)*20+env(safe-area-inset-bottom))] z-(--mw-z-toast) flex flex-col items-center gap-2 px-4 md:bottom-6"
      >
        {items.map((t) => (
          <div
            key={t.id}
            onPointerEnter={() => window.clearTimeout(timers.current.get(t.id))}
            onPointerLeave={() => !t.action && schedule(t.id)}
            className={cx(
              'pointer-events-auto flex w-full max-w-md items-center gap-3 rounded-md bg-text py-2 pr-1 pl-4 text-small text-canvas shadow-3',
              'transition-[opacity,transform] duration-(--mw-duration-smooth) ease-spring-smooth starting:translate-y-2 starting:opacity-0',
            )}
          >
            <Icon as={ICON[t.tone]} />
            <div className="min-w-0 flex-1 py-1.5">{t.message}</div>
            {t.action && (
              <button
                type="button"
                className="min-h-11 rounded-sm px-3 font-semibold underline-offset-2 hover:underline"
                onClick={() => {
                  t.action?.onClick()
                  dismiss(t.id)
                }}
              >
                {t.action.label}
              </button>
            )}
            <button
              type="button"
              aria-label="Dismiss"
              className="flex size-11 items-center justify-center rounded-sm opacity-80 hover:opacity-100"
              onClick={() => dismiss(t.id)}
            >
              <Icon as={X} size="sm" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}
