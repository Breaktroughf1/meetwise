import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { Spinner } from '../../components/Spinner'
import { Alert, Button, TextField } from '../../components/ui'
import { ApiError, createInvite, getWorkspace, removeMember, revokeInvite } from '../../lib/api'
import { formatDate } from '../../lib/dates'
import type { WorkspaceMember } from '../../lib/types'
import { NotFoundPage } from '../../pages/NotFoundPage'

export const INVITE_HELP =
  'Invitation links work once, for the address you enter, and expire after 7 days. Send the link to the person yourself.'

/** S-11 workspace: members, invitations (admins) and leaving (TEAM-01, TEAM-02). */
export function WorkspacePage() {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const ws = useQuery({ queryKey: ['workspace', id], queryFn: () => getWorkspace(id) })
  const refresh = () => void queryClient.invalidateQueries({ queryKey: ['workspace', id] })
  const [email, setEmail] = useState('')
  const [link, setLink] = useState<string | null>(null)
  const [emailedTo, setEmailedTo] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)
  const [removing, setRemoving] = useState<WorkspaceMember | null>(null)

  const invite = useMutation({
    mutationFn: () => createInvite(id, email.trim()),
    onSuccess: (inv) => {
      setLink(`${window.location.origin}/invite/${inv.token}`)
      setEmailedTo(inv.emailed ? inv.email : null)
      setEmail('')
      setCopied(false)
      refresh()
    },
  })
  const revoke = useMutation({ mutationFn: (inviteId: string) => revokeInvite(id, inviteId), onSuccess: refresh })
  const remove = useMutation({
    mutationFn: (m: WorkspaceMember) => removeMember(id, m.user_id),
    onSuccess: (_r, m) => {
      setRemoving(null)
      if (m.is_you) {
        void queryClient.invalidateQueries({ queryKey: ['workspaces'] })
        navigate('/workspaces', { replace: true })
      } else refresh()
    },
    onError: () => setRemoving(null),
  })

  if (ws.isLoading) return <Spinner label="Loading workspace" />
  if (ws.error) {
    if (ws.error instanceof ApiError && ws.error.status === 404) return <NotFoundPage />
    return <Alert kind="error">{(ws.error as Error).message}</Alert>
  }
  const w = ws.data!
  const admin = w.role === 'admin'
  const error = invite.error ?? revoke.error ?? remove.error

  return (
    <section aria-labelledby="ws-name" className="max-w-2xl space-y-5">
      <div>
        <Link to="/workspaces" className="text-small text-accent underline">
          All workspaces
        </Link>
        <h1 id="ws-name" className="mt-1 text-title font-semibold break-words">
          {w.name}
        </h1>
        <p className="text-small text-muted">
          You are {admin ? 'an admin' : 'a member'}.{' '}
          <Link to={`/meetings?space=${w.id}`} className="text-accent underline">
            Meetings in this workspace
          </Link>
        </p>
      </div>

      <section aria-labelledby="members-title" className="rounded-lg border border-border bg-surface p-5">
        <h2 id="members-title" className="text-heading font-semibold">
          Members ({w.members.length})
        </h2>
        <ul className="mt-3 divide-y divide-border">
          {w.members.map((m) => (
            <li key={m.user_id} className="flex items-center justify-between gap-3 py-2 text-small">
              <span className="break-all">
                {m.label}
                {m.is_you && ' (you)'} · {m.role === 'admin' ? 'Admin' : 'Member'}
              </span>
              {(m.is_you || admin) && (
                <Button variant="ghost" className="px-2 py-1" onClick={() => setRemoving(m)}>
                  {m.is_you ? 'Leave' : 'Remove'}
                </Button>
              )}
            </li>
          ))}
        </ul>
      </section>

      {admin && (
        <section aria-labelledby="invite-title" className="rounded-lg border border-border bg-surface p-5">
          <h2 id="invite-title" className="text-heading font-semibold">
            Invite people
          </h2>
          <p className="mt-1 text-small text-text">{INVITE_HELP}</p>
          <form
            className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-end"
            onSubmit={(e) => {
              e.preventDefault()
              if (email.trim()) invite.mutate()
            }}
          >
            <TextField
              className="flex-1"
              type="email"
              label="Email address"
              value={email}
              maxLength={254}
              onChange={(e) => setEmail(e.target.value)}
            />
            <Button type="submit" disabled={!email.trim() || invite.isPending}>
              Create invitation link
            </Button>
          </form>
          {link && (
            <div className="mt-3 rounded-md border border-border bg-sunken p-3">
              {emailedTo && <p className="mb-2 text-small text-text">We also emailed the link to {emailedTo}.</p>}
              <TextField label="Invitation link" value={link} readOnly onFocus={(e) => e.currentTarget.select()} />
              <Button
                variant="secondary"
                className="mt-2"
                onClick={() =>
                  void navigator.clipboard.writeText(link).then(() => setCopied(true), () => setCopied(false))
                }
              >
                Copy link
              </Button>
              <span role="status" aria-live="polite" className="ml-2 text-small text-text">
                {copied ? 'Link copied' : ''}
              </span>
            </div>
          )}
          {w.invites.length > 0 && (
            <>
              <h3 className="mt-4 text-small font-semibold">Open invitations</h3>
              <ul className="mt-2 divide-y divide-border">
                {w.invites.map((i) => (
                  <li key={i.id} className="flex items-center justify-between gap-3 py-2 text-small">
                    <span className="break-all">
                      {i.email} · expires {formatDate(i.expires_at.slice(0, 10))}
                    </span>
                    <Button variant="ghost" className="px-2 py-1" aria-label={`Revoke invitation for ${i.email}`} onClick={() => revoke.mutate(i.id)}>
                      Revoke
                    </Button>
                  </li>
                ))}
              </ul>
            </>
          )}
        </section>
      )}
      {error && <Alert kind="error">{(error as Error).message}</Alert>}
      {removing && (
        <ConfirmDialog
          title={removing.is_you ? `Leave “${w.name}”?` : `Remove ${removing.label}?`}
          body={
            removing.is_you
              ? "You will no longer see this workspace's meetings. Your own meetings in it stay with the workspace."
              : 'They will no longer see this workspace or its meetings.'
          }
          confirmLabel={removing.is_you ? 'Leave workspace' : 'Remove member'}
          busy={remove.isPending}
          busyLabel="Removing…"
          onConfirm={() => remove.mutate(removing)}
          onCancel={() => setRemoving(null)}
        />
      )}
    </section>
  )
}
