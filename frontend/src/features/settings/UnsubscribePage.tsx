import { useMutation } from '@tanstack/react-query'
import { useSearchParams } from 'react-router'
import { Alert, Button, PublicLayout } from '../../components/ui'
import { unsubscribeReminders } from '../../lib/api'

export const UNSUBSCRIBED = "You won't get reminder emails any more. You can turn them back on in Settings."
export const UNSUBSCRIBE_INVALID = 'This link is not valid. You can turn reminder emails off in Settings.'

/** ENG-01 opt-out from the email link. A button (not automatic) so link scanners cannot
 * unsubscribe anyone. Works without signing in. */
export function UnsubscribePage() {
  const [params] = useSearchParams()
  const stop = useMutation({ mutationFn: () => unsubscribeReminders(params.get('u') ?? '', params.get('t') ?? '') })
  return (
    <PublicLayout width="max-w-md">
      <div className="space-y-4">
      <h1 className="text-title font-semibold">Reminder emails</h1>
      {stop.isSuccess ? (
        <p role="status">{UNSUBSCRIBED}</p>
      ) : (
        <>
          <p className="text-small text-text">Stop the daily email about tasks due today or overdue?</p>
          <Button onClick={() => stop.mutate()} disabled={stop.isPending}>
            Stop reminder emails
          </Button>
        </>
      )}
      {stop.error && <Alert kind="error">{UNSUBSCRIBE_INVALID}</Alert>}
      </div>
    </PublicLayout>
  )
}
