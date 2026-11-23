import { Users } from 'lucide-react'
import { useMutation } from '@tanstack/react-query'
import { useNavigate, useParams } from 'react-router'
import { Alert, Button, Icon, Page } from '../../components/ui'
import { acceptInvite } from '../../lib/api'

export const INVITE_UNUSABLE =
  "This invitation can't be used. It may have expired or been used, or it was sent to a different email address."

/** /invite/:token — join a workspace from an invitation link (TEAM-01). */
export function AcceptInvitePage() {
  const { token = '' } = useParams()
  const navigate = useNavigate()
  const accept = useMutation({
    mutationFn: () => acceptInvite(token),
    onSuccess: (r) => navigate(`/workspaces/${r.workspace_id}`, { replace: true }),
  })
  return (
    <Page width="reading" labelledBy="invite-title" className="max-w-lg space-y-6">
      <div className="rounded-lg bg-surface p-6 shadow-1">
        <span className="flex size-11 items-center justify-center rounded-full bg-accent/10 text-accent">
          <Icon as={Users} />
        </span>
        <h1 id="invite-title" className="mt-4 text-title font-semibold">
          Join a workspace
        </h1>
        <p className="mt-2 text-small text-muted">
          You were invited to a MeetWise workspace. Members can read its meetings and update the tasks linked to them.
        </p>
        <Button className="mt-5" onClick={() => accept.mutate()} loading={accept.isPending}>
          {accept.isPending ? 'Joining…' : 'Join workspace'}
        </Button>
        {accept.error && (
          <div className="mt-4">
            <Alert kind="error">{INVITE_UNUSABLE}</Alert>
          </div>
        )}
      </div>
    </Page>
  )
}
