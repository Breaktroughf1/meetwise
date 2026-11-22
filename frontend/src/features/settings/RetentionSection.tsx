import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Alert } from '../../components/ui'
import { updateRetention, type Profile, type RetentionDays } from '../../lib/api'

export const RETENTION_OPTIONS: { value: RetentionDays; label: string }[] = [
  { value: 7, label: '7 days' },
  { value: 30, label: '30 days (default)' },
  { value: -1, label: 'Keep until I delete the meeting' },
]

/** PRV-01: how long recordings are kept after processing. Transcripts and notes always stay. */
export function RetentionSection({ profile }: { profile: Profile }) {
  const queryClient = useQueryClient()
  const [saved, setSaved] = useState(false)
  const save = useMutation({
    mutationFn: (days: RetentionDays) => updateRetention(days),
    onSuccess: (p) => {
      queryClient.setQueryData(['me'], p)
      setSaved(true)
    },
  })
  return (
    <section aria-labelledby="retention-title" className="rounded-lg border border-border bg-surface p-5">
      <h2 id="retention-title" className="text-heading font-semibold">
        Audio retention
      </h2>
      <fieldset className="mt-3">
        <legend className="text-small text-text">
          Delete recordings this long after they are processed. Transcripts and notes are kept.
        </legend>
        <div className="mt-2 space-y-2">
          {RETENTION_OPTIONS.map((o) => (
            <label key={o.value} className="flex items-center gap-2 text-small">
              <input
                type="radio"
                name="retention"
                value={o.value}
                checked={profile.audio_retention_days === o.value}
                disabled={save.isPending}
                onChange={() => {
                  setSaved(false)
                  save.mutate(o.value)
                }}
              />
              {o.label}
            </label>
          ))}
        </div>
      </fieldset>
      {saved && (
        <p role="status" className="mt-2 text-small text-success">
          <span aria-hidden="true">✓ </span>Saved
        </p>
      )}
      {save.error && <Alert kind="error">{(save.error as Error).message}</Alert>}
    </section>
  )
}
