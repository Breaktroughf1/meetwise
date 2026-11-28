import { Trash } from 'lucide-react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { Alert, Button, Page, PageHeader, Spinner, SuccessText, TextField } from '../../components/ui'
import { deleteMe, getMe, updateMe } from '../../lib/api'
import { formatDate } from '../../lib/dates'
import { ACCOUNT_DELETED_KEY } from '../../lib/messages'
import { supabase } from '../../lib/supabase'
import { AppearanceSection } from './AppearanceSection'
import { DataSection } from './DataSection'
import { RemindersSection } from './RemindersSection'
import { RetentionSection } from './RetentionSection'
import { TwoStepSection } from './TwoStepSection'
import { GrievanceContact } from '../../pages/PrivacyPage'
import { SourceLink } from '../../components/SourceLink'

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
    <Page width="reading" labelledBy="settings-title" className="space-y-6">
      <PageHeader id="settings-title" title="Settings" />

      <section aria-labelledby="profile-title" className="rounded-lg bg-surface p-5 shadow-1 sm:p-6">
        <h2 id="profile-title" className="text-heading font-semibold">
          Profile
        </h2>
        <dl className="mt-4 grid grid-cols-[8rem_minmax(0,1fr)] gap-y-2 text-small">
          <dt className="text-muted">Email</dt>
          <dd className="break-all">{profile.email ?? '—'}</dd>
          <dt className="text-muted">Member since</dt>
          <dd>{formatDate(profile.created_at.slice(0, 10))}</dd>
          <dt className="text-muted">Meetings</dt>
          <dd className="tabular-nums">{profile.meetings}</dd>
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
          <Button type="submit" variant="secondary" disabled={name === null} loading={save.isPending}>
            {save.isPending ? 'Saving…' : 'Save'}
          </Button>
        </form>
        {saved && (
          <SuccessText className="mt-3">Saved</SuccessText>
        )}
        {save.error && <Alert kind="error">{(save.error as Error).message}</Alert>}
      </section>

      <AppearanceSection />

      <TwoStepSection />

      <RetentionSection profile={profile} />

      <RemindersSection profile={profile} />

      <DataSection />

      <section aria-labelledby="legal-title" className="rounded-lg bg-surface p-5 shadow-1 sm:p-6">
        <h2 id="legal-title" className="text-heading font-semibold">
          Privacy and terms
        </h2>
        <ul className="mt-3 space-y-1 text-small">
          <li>
            <Link to="/privacy" className="inline-flex min-h-11 items-center font-medium text-accent underline underline-offset-2">
              Privacy Notice
            </Link>
          </li>
          <li>
            <Link to="/terms" className="inline-flex min-h-11 items-center font-medium text-accent underline underline-offset-2">
              Terms of use
            </Link>
          </li>
          <li>
            <Link to="/pricing" className="inline-flex min-h-11 items-center font-medium text-accent underline underline-offset-2">
              Plans and pricing
            </Link>
          </li>
          <li>
            <SourceLink className="inline-flex min-h-11 items-center font-medium text-accent underline underline-offset-2" />
          </li>
          {profile.is_admin && (
            <li>
              <Link to="/admin/metrics" className="inline-flex min-h-11 items-center font-medium text-accent underline underline-offset-2">
                Metrics (admins)
              </Link>
            </li>
          )}
        </ul>
        <div className="mt-2 text-small text-text">
          <GrievanceContact />
        </div>
      </section>

      <section aria-labelledby="delete-title" className="rounded-lg bg-surface p-5 shadow-1 ring-1 ring-danger/40 sm:p-6">
        <h2 id="delete-title" className="text-heading font-semibold text-danger">
          Delete account
        </h2>
        <p className="mt-2 text-small text-text">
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
          <Button type="submit" variant="danger" icon={Trash} disabled={confirmText !== 'DELETE'} loading={remove.isPending}>
            {remove.isPending ? 'Deleting…' : 'Delete my account'}
          </Button>
        </form>
        {remove.error && <Alert kind="error">{(remove.error as Error).message}</Alert>}
      </section>
    </Page>
  )
}
