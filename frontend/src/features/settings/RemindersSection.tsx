import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Alert, Checkbox, SuccessText } from '../../components/ui'
import { updateReminders, type Profile } from '../../lib/api'

/** ENG-01: daily email at 08:00 IST listing tasks due today or overdue. */
export function RemindersSection({ profile }: { profile: Profile }) {
  const queryClient = useQueryClient()
  const [saved, setSaved] = useState(false)
  const save = useMutation({
    mutationFn: (on: boolean) => updateReminders(on),
    onSuccess: (p) => {
      queryClient.setQueryData(['me'], p)
      setSaved(true)
    },
  })
  return (
    <section aria-labelledby="reminders-title" className="rounded-lg bg-surface p-5 shadow-1 sm:p-6">
      <h2 id="reminders-title" className="text-heading font-semibold">
        Email reminders
      </h2>
      <div className="mt-3">
        <Checkbox
          label="Email me at 8:00 (IST) when I have tasks due today or overdue"
          checked={profile.reminders_enabled}
          disabled={save.isPending}
          onChange={(e) => {
            setSaved(false)
            save.mutate(e.target.checked)
          }}
        />
      </div>
      {saved && (
        <SuccessText className="mt-3">Saved</SuccessText>
      )}
      {save.error && <Alert kind="error">{(save.error as Error).message}</Alert>}
    </section>
  )
}
