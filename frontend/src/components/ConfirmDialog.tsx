import { useRef } from 'react'
import { Button } from './primitives/Button'
import { Dialog } from './primitives/Dialog'

/** Confirmation for destructive or costly actions; Cancel has focus, the action is set apart. */
export function ConfirmDialog({
  title,
  body,
  confirmLabel,
  busy,
  busyLabel = 'Deleting…',
  tone = 'danger',
  onConfirm,
  onCancel,
}: {
  title: string
  body: string
  confirmLabel: string
  busy?: boolean
  busyLabel?: string
  tone?: 'danger' | 'primary'
  onConfirm: () => void
  onCancel: () => void
}) {
  const cancelRef = useRef<HTMLButtonElement>(null)
  return (
    <Dialog
      role="alertdialog"
      size="sm"
      title={title}
      description={body}
      onClose={onCancel}
      initialFocus={cancelRef}
      hideClose
      footer={
        <>
          <Button ref={cancelRef} variant="secondary" onClick={onCancel}>
            Cancel
          </Button>
          <Button variant={tone} onClick={onConfirm} loading={busy}>
            {busy ? busyLabel : confirmLabel}
          </Button>
        </>
      }
    />
  )
}
