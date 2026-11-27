import { CircleAlert } from 'lucide-react'
import type { InputHTMLAttributes, ReactNode } from 'react'
import { forwardRef, useId } from 'react'
import { cx } from './cx'
import { Icon } from './Icon'

const box = 'mt-0.5 size-5 shrink-0 cursor-pointer disabled:cursor-not-allowed'

function ErrorText({ id, error }: { id: string; error?: string | undefined }) {
  if (!error) return null
  return (
    <p id={id} className="mt-1 flex items-start gap-1.5 text-small text-danger">
      <Icon as={CircleAlert} size="sm" className="mt-0.5" />
      <span>{error}</span>
    </p>
  )
}

export type CheckboxProps = InputHTMLAttributes<HTMLInputElement> & {
  label: ReactNode
  hint?: ReactNode
  error?: string | undefined
}

/** Native checkbox in the brand colour; the whole 44 px row is clickable through the label. */
export const Checkbox = forwardRef<HTMLInputElement, CheckboxProps>(function Checkbox(
  { label, hint, error, id, className, ...props },
  ref,
) {
  const auto = useId()
  const inputId = id ?? auto
  const describedBy = [error ? `${inputId}-err` : null, hint ? `${inputId}-hint` : null].filter(Boolean).join(' ')
  return (
    <div className={className}>
      <div className="flex min-h-11 items-start gap-3 py-2.5">
        <input
          ref={ref}
          id={inputId}
          type="checkbox"
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy || undefined}
          className={box}
          {...props}
        />
        <div className="min-w-0">
          <label htmlFor={inputId} className="cursor-pointer text-small text-text">
            {label}
          </label>
          {hint && (
            <p id={`${inputId}-hint`} className="mt-0.5 text-caption text-muted">
              {hint}
            </p>
          )}
        </div>
      </div>
      <ErrorText id={`${inputId}-err`} error={error} />
    </div>
  )
})

export type ChoiceOption<V extends string> = { value: V; label: ReactNode; hint?: ReactNode; disabled?: boolean }

/** Vertical radio group with a visible legend. */
export function RadioGroup<V extends string>({
  legend,
  name,
  options,
  value,
  onChange,
  disabled,
  className,
}: {
  legend: ReactNode
  name: string
  options: ChoiceOption<V>[]
  value: V
  onChange: (value: V) => void
  disabled?: boolean
  className?: string
}) {
  const base = useId()
  return (
    <fieldset className={className} disabled={disabled}>
      <legend className="text-small font-medium text-text">{legend}</legend>
      <div className="mt-1">
        {options.map((o) => {
          const id = `${base}-${o.value}`
          return (
            <div key={o.value} className="flex min-h-11 items-start gap-3 py-2.5">
              <input
                id={id}
                type="radio"
                name={name}
                value={o.value}
                checked={value === o.value}
                disabled={o.disabled}
                onChange={() => onChange(o.value)}
                aria-describedby={o.hint ? `${id}-hint` : undefined}
                className={box}
              />
              <div>
                <label htmlFor={id} className="cursor-pointer text-small text-text">
                  {o.label}
                </label>
                {o.hint && (
                  <p id={`${id}-hint`} className="mt-0.5 text-caption text-muted">
                    {o.hint}
                  </p>
                )}
              </div>
            </div>
          )
        })}
      </div>
    </fieldset>
  )
}

/** Segmented control: native radios (arrow keys, one tab stop) styled as segments. With more
 * than three options it becomes a 2-column grid on narrow screens so labels never squeeze. */
export function SegmentedControl<V extends string>({
  legend,
  hideLegend = false,
  name,
  options,
  value,
  onChange,
  className,
}: {
  legend: ReactNode
  hideLegend?: boolean
  name: string
  options: ChoiceOption<V>[]
  value: V
  onChange: (value: V) => void
  className?: string
}) {
  const base = useId()
  const many = options.length > 3
  return (
    <fieldset className={className}>
      <legend className={hideLegend ? 'sr-only' : 'text-small font-medium text-text'}>{legend}</legend>
      <div
        className={cx(
          'grid gap-1 rounded-md bg-sunken p-1',
          !hideLegend && 'mt-1.5',
          many ? 'grid-cols-2 sm:auto-cols-fr sm:grid-flow-col sm:grid-cols-none' : 'auto-cols-fr grid-flow-col',
        )}
      >
        {options.map((o) => {
          const id = `${base}-${o.value}`
          return (
            <div key={o.value} className="relative">
              <input
                id={id}
                type="radio"
                name={name}
                value={o.value}
                checked={value === o.value}
                disabled={o.disabled}
                onChange={() => onChange(o.value)}
                className="peer absolute inset-0 z-[1] size-full cursor-pointer opacity-0 disabled:cursor-not-allowed"
              />
              <label
                htmlFor={id}
                className={cx(
                  'flex min-h-11 cursor-pointer items-center justify-center rounded-sm px-3 text-center text-small font-medium text-muted',
                  'transition-[background-color,color,box-shadow] duration-(--mw-duration-snappy) ease-spring-snappy',
                  'hover:text-text peer-checked:bg-surface peer-checked:text-text peer-checked:shadow-1',
                  'peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent',
                  'peer-disabled:cursor-not-allowed peer-disabled:opacity-55',
                )}
              >
                {o.label}
              </label>
            </div>
          )
        })}
      </div>
    </fieldset>
  )
}
