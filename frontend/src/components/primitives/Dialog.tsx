import { X } from 'lucide-react'
import type { ReactNode, RefObject } from 'react'
import { createContext, useCallback, useContext, useEffect, useId, useRef } from 'react'
import { IconButton } from './Button'
import { cx } from './cx'

/**
 * Modal dialog and sheet on the native <dialog> element: focus is trapped and restored, Escape
 * closes, the page behind is inert, and the scrim comes from ::backdrop. Mount it to open it.
 *
 * Motion (tokens): enter with the smooth spring; exit along the same path with a short fade
 * (`requestClose` waits for it, then calls onClose). Reduced motion turns both into fades.
 * - variant "dialog": centred, rises 8 px into place.
 * - variant "sheet": bottom sheet on phones (slides up), side panel from the right on wider screens.
 */
type DialogContextValue = { requestClose: () => void; titleId: string; descriptionId: string }
const DialogContext = createContext<DialogContextValue | null>(null)

/** Close the surrounding dialog with its exit motion (for buttons inside it). */
export function useDialogClose(): () => void {
  const ctx = useContext(DialogContext)
  if (!ctx) throw new Error('useDialogClose must be used inside <Dialog>')
  return ctx.requestClose
}

const SIZE = { sm: 'sm:max-w-sm', md: 'sm:max-w-lg', lg: 'sm:max-w-2xl', xl: 'sm:max-w-3xl' } as const

export function Dialog({
  title,
  description,
  children,
  footer,
  onClose,
  size = 'md',
  variant = 'dialog',
  role = 'dialog',
  initialFocus,
  closeLabel = 'Close',
  hideClose = false,
  className,
}: {
  title: ReactNode
  description?: ReactNode
  children?: ReactNode
  footer?: ReactNode
  onClose: () => void
  size?: keyof typeof SIZE
  variant?: 'dialog' | 'sheet'
  role?: 'dialog' | 'alertdialog'
  initialFocus?: RefObject<HTMLElement | null>
  closeLabel?: string
  hideClose?: boolean
  className?: string
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const closing = useRef(false)
  const titleId = useId()
  const descriptionId = useId()
  const onCloseRef = useRef(onClose)
  useEffect(() => {
    onCloseRef.current = onClose
  })

  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    if (!dialog.open) dialog.showModal()
    initialFocus?.current?.focus()
    return () => {
      if (dialog.open) dialog.close() // restores focus to the element that opened it
    }
    // Open once on mount; initialFocus is a ref.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const requestClose = useCallback(() => {
    const dialog = ref.current
    if (!dialog || closing.current) return
    closing.current = true
    dialog.dataset.closing = 'true'
    const ms = parseFloat(getComputedStyle(dialog).transitionDuration || '0') * 1000
    if (!ms) onCloseRef.current()
    else window.setTimeout(() => onCloseRef.current(), ms)
  }, [])

  const sheet = variant === 'sheet'
  return (
    <DialogContext.Provider value={{ requestClose, titleId, descriptionId }}>
      <dialog
        ref={ref}
        role={role === 'alertdialog' ? 'alertdialog' : undefined}
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={description ? descriptionId : undefined}
        onCancel={(e) => {
          e.preventDefault() // Escape: close with the exit motion
          requestClose()
        }}
        onKeyDown={(e) => {
          if (e.key === 'Escape') {
            e.preventDefault() // one path for every browser (requestClose ignores repeats)
            requestClose()
          }
        }}
        onClick={(e) => {
          if (e.target === e.currentTarget) requestClose() // click on the scrim
        }}
        className={cx(
          'flex flex-col overflow-hidden bg-surface p-0 text-text shadow-3 outline-none',
          'transition-[opacity,transform,overlay,display] transition-discrete',
          'opacity-100 duration-(--mw-duration-smooth) ease-spring-smooth',
          'data-[closing=true]:opacity-0 data-[closing=true]:duration-(--mw-duration-fade) data-[closing=true]:ease-exit',
          'starting:open:opacity-0',
          sheet
            ? cx(
                // phone: bottom sheet
                'mt-auto mb-0 max-h-[92dvh] w-full max-w-none rounded-t-lg',
                'translate-y-0 starting:open:translate-y-full data-[closing=true]:translate-y-full',
                // tablet and up: side panel
                'sm:my-0 sm:mr-0 sm:ml-auto sm:h-dvh sm:max-h-dvh sm:max-w-md sm:rounded-none sm:rounded-l-lg',
                'sm:translate-y-0 sm:starting:open:translate-x-full sm:starting:open:translate-y-0 sm:data-[closing=true]:translate-x-full sm:data-[closing=true]:translate-y-0',
              )
            : cx(
                'm-auto max-h-[90dvh] w-[calc(100%-var(--spacing)*8)] rounded-lg',
                SIZE[size],
                'translate-y-0 starting:open:translate-y-2 data-[closing=true]:translate-y-2',
              ),
          className,
        )}
      >
        {sheet && <span aria-hidden="true" className="mx-auto mt-2 h-1 w-10 shrink-0 rounded-full bg-border sm:hidden" />}
        <header className="flex shrink-0 items-start justify-between gap-3 px-5 pt-4 pb-2 sm:px-6">
          <div className="min-w-0 pt-2">
            <h2 id={titleId} className="text-heading font-semibold">
              {title}
            </h2>
            {description && (
              <p id={descriptionId} className="mt-1 text-small text-muted">
                {description}
              </p>
            )}
          </div>
          {!hideClose && <IconButton label={closeLabel} icon={X} onClick={requestClose} className="-mr-2" />}
        </header>
        <div className="min-h-0 flex-1 overflow-y-auto px-5 pb-5 sm:px-6">{children}</div>
        {footer && (
          <footer className="flex shrink-0 flex-wrap justify-end gap-2 border-t border-border px-5 py-3 pb-[max(var(--spacing)*3,env(safe-area-inset-bottom))] sm:px-6">
            {footer}
          </footer>
        )}
      </dialog>
    </DialogContext.Provider>
  )
}
