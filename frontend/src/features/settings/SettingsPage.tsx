import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { Spinner } from '../../components/Spinner'
import { Alert, Button, TextField } from '../../components/ui'
import { deleteMe, getMe, updateMe } from '../../lib/api'
import { formatDate } from '../../lib/dates'
import { ACCOUNT_DELETED_KEY } from '../../lib/messages'
import { supabase } from '../../lib/supabase'
import { DataSection } from './DataSection'
import { RemindersSection } from './RemindersSection'
import { RetentionSection } from './RetentionSection'
import { TwoStepSection } from './TwoStepSection'
import { GrievanceContact } from '../../pages/PrivacyPage'

export function SettingsPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const me = useQuery({ queryKey: ['me'], queryFn: getMe })
  const [name, setName] = useState<string | null>(null)
  const [confirmText, setConfirmText] = useState('')
  const [saved, setSaved] = useState(false)

  const save = useMutation({
    mutationFn: (value: string) => updateMe(value.trim() || null),
    onSuccess: (profile) => {
      queryClient.setQueryData(['me'], profile)
      setName(null)
      setSaved(true)
    },
  })
  const remove = useMutation({
    mutationFn: deleteMe,
    onSuccess: async () => {
      try {
        sessionStorage.setItem(ACCOUNT_DELETED_KEY, '1')
      } catch {
        /* storage unavailable */
      }
      queryClient.clear()
      await supabase.auth.signOut({ scope: 'local' })
      navigate('/login', { replace: true })
    },
  })

  if (me.isLoading) return <Spinner label="Loading settings" />
  if (me.error) return <Alert kind="error">{(me.error as Error).message}</Alert>
  const profile = me.data!
  const displayName = name ?? profile.display_name ?? ''

  function submitName(e: FormEvent) {
    e.preventDefault()
    setSaved(false)
    save.mutate(displayName)
  }

  return (
    <section aria-labelledby="settings-title" className="max-w-2xl space-y-6">
      <h1 id="settings-title" className="text-2xl font-semibold">
        Settings
      </h1>

      <section aria-labelledby="profile-title" className="rounded-xl border border-slate-200 bg-white p-5">
        <h2 id="profile-title" className="text-lg font-semibold">
          Profile
        </h2>
        <dl className="mt-3 grid grid-cols-[8rem_1fr] gap-y-2 text-sm">
          <dt className="text-slate-500">Email</dt>
          <dd className="break-all">{profile.email ?? '—'}</dd>
          <dt className="text-slate-500">Member since</dt>
          <dd>{formatDate(profile.created_at.slice(0, 10))}</dd>
          <dt className="text-slate-500">Meetings</dt>
          <dd>{profile.meetings}</dd>
        </dl>
        <form onSubmit={submitName} className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-end">
          <TextField
            label="Display name"
            value={displayName}
            maxLength={80}
            onChange={(e) => {
              setSaved(false)
              setName(e.target.value)
            }}
            className="flex-1"
          />
          <Button type="submit" variant="secondary" disabled={save.isPending || name === null}>
            {save.isPending ? 'Saving…' : 'Save'}
          </Button>
        </form>
        {saved && (
          <p role="status" className="mt-2 text-sm text-emerald-800">
            <span aria-hidden="true">✓ </span>Saved
          </p>
        )}
        {save.error && <Alert kind="error">{(save.error as Error).message}</Alert>}
      </section>

      <TwoStepSection />

      <RetentionSection profile={profile} />

      <RemindersSection profile={profile} />

      <DataSection />

      <section aria-labelledby="legal-title" className="rounded-xl border border-slate-200 bg-white p-5">
        <h2 id="legal-title" className="text-lg font-semibold">
          Privacy and terms
        </h2>
        <ul className="mt-2 space-y-1 text-sm">
          <li>
            <Link to="/privacy" className="text-indigo-700 underline">
              Privacy Notice
            </Link>
          </li>
          <li>
            <Link to="/terms" className="text-indigo-700 underline">
              Terms of use
            </Link>
          </li>
          <li>
            <Link to="/pricing" className="text-indigo-700 underline">
              Plans and pricing
            </Link>
          </li>
          {profile.is_admin && (
            <li>
              <Link to="/admin/metrics" className="text-indigo-700 underline">
                Metrics (admins)
              </Link>
            </li>
          )}
        </ul>
        <div className="mt-2 text-sm text-slate-700">
          <GrievanceContact />
        </div>
      </section>

      <section aria-labelledby="delete-title" className="rounded-xl border border-red-200 bg-white p-5">
        <h2 id="delete-title" className="text-lg font-semibold text-red-800">
          Delete account
        </h2>
        <p className="mt-2 text-sm text-slate-700">
          This permanently deletes your account and every meeting in it: recordings, transcripts, notes,
          decisions and tasks. It cannot be undone.
        </p>
        <form
          className="mt-4 space-y-3"
          onSubmit={(e) => {
            e.preventDefault()
            if (confirmText === 'DELETE') remove.mutate()
          }}
        >
          <TextField
            label="Type DELETE to confirm"
            value={confirmText}
            autoComplete="off"
            onChange={(e) => setConfirmText(e.target.value)}
          />
          <Button type="submit" variant="danger" disabled={confirmText !== 'DELETE' || remove.isPending}>
            {remove.isPending ? 'Deleting…' : 'Delete my account'}
          </Button>
        </form>
        {remove.error && <Alert kind="error">{(remove.error as Error).message}</Alert>}
      </section>
    </section>
  )
}
