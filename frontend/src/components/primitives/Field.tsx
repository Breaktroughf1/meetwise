import { ChevronDown, CircleAlert } from 'lucide-react'
import type { InputHTMLAttributes, ReactNode, SelectHTMLAttributes, TextareaHTMLAttributes } from 'react'
import { forwardRef, useId } from 'react'
import { cx } from './cx'
import { Icon } from './Icon'

/** Shared control look: 44 px tall, 16 px text (no iOS zoom), control-strength border. */
export const controlClasses = cx(
  'block w-full min-h-11 rounded-md border border-border-strong bg-surface px-3 text-body text-text',
  'placeholder:text-muted disabled:cursor-not-allowed disabled:bg-sunken disabled:text-muted',
  'aria-[invalid=true]:border-danger aria-[invalid=true]:ring-1 aria-[invalid=true]:ring-danger',
)

type FieldChrome = {
  label: ReactNode
  /** Optional suffix shown after the label, e.g. "(optional)". */
  labelSuffix?: ReactNode
  hint?: ReactNode
  error?: string | undefined
  /** Content placed beside the control (e.g. an Add button). */
  trailing?: ReactNode
  className?: string | undefined
}

function useFieldIds(id: string | undefined, hint: ReactNode, error: string | undefined) {
  const auto = useId()
  const inputId = id ?? auto
  const describedBy = [error ? `${inputId}-err` : null, hint ? `${inputId}-hint` : null].filter(Boolean).join(' ')
  return { inputId, describedBy: describedBy || undefined }
}

export function FieldShell({
  inputId,
  label,
  labelSuffix,
  hint,
  error,
  trailing,
  className,
  children,
}: FieldChrome & { inputId: string; children: ReactNode }) {
  return (
    <div className={className}>
      <label htmlFor={inputId} className="block text-small font-medium text-text">
        {label}
        {labelSuffix && <span className="font-normal text-muted"> {labelSuffix}</span>}
      </label>
      <div className="mt-1.5 flex gap-2">
        <div className="relative min-w-0 flex-1">{children}</div>
        {trailing}
      </div>
      {hint && (
        <p id={`${inputId}-hint`} className="mt-1.5 text-caption text-muted">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${inputId}-err`} className="mt-1.5 flex items-start gap-1.5 text-small text-danger">
          <Icon as={CircleAlert} size="sm" className="mt-0.5" />
          <span>{error}</span>
        </p>
      )}
    </div>
  )
}

export type TextFieldProps = InputHTMLAttributes<HTMLInputElement> & FieldChrome

export const TextField = forwardRef<HTMLInputElement, TextFieldProps>(function TextField(
  { label, labelSuffix, error, hint, trailing, id, className, ...props },
  ref,
) {
  const { inputId, describedBy } = useFieldIds(id, hint, error)
  return (
    <FieldShell {...{ inputId, label, labelSuffix, hint, error, trailing, className }}>
      <input
        ref={ref}
        id={inputId}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
        className={controlClasses}
        {...props}
      />
    </FieldShell>
  )
})

export type TextAreaProps = TextareaHTMLAttributes<HTMLTextAreaElement> & FieldChrome

export const TextArea = forwardRef<HTMLTextAreaElement, TextAreaProps>(function TextArea(
  { label, labelSuffix, error, hint, trailing, id, className, rows = 4, ...props },
  ref,
) {
  const { inputId, describedBy } = useFieldIds(id, hint, error)
  return (
    <FieldShell {...{ inputId, label, labelSuffix, hint, error, trailing, className }}>
      <textarea
        ref={ref}
        id={inputId}
        rows={rows}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
        className={cx(controlClasses, 'py-2.5 leading-6')}
        {...props}
      />
    </FieldShell>
  )
})

export type SelectFieldProps = SelectHTMLAttributes<HTMLSelectElement> & FieldChrome

export const SelectField = forwardRef<HTMLSelectElement, SelectFieldProps>(function SelectField(
  { label, labelSuffix, error, hint, trailing, id, className, children, ...props },
  ref,
) {
  const { inputId, describedBy } = useFieldIds(id, hint, error)
  return (
    <FieldShell {...{ inputId, label, labelSuffix, hint, error, trailing, className }}>
      <select
        ref={ref}
        id={inputId}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
        className={cx(controlClasses, 'appearance-none pr-10')}
        {...props}
      >
        {children}
      </select>
      <Icon as={ChevronDown} className="pointer-events-none absolute top-1/2 right-3 -translate-y-1/2 text-muted" />
    </FieldShell>
  )
})
