import { useMutation } from '@tanstack/react-query'
import { useNavigate, useParams } from 'react-router'
import { Alert, Button } from '../../components/ui'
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
    <section aria-labelledby="invite-title" className="max-w-lg space-y-4">
      <h1 id="invite-title" className="text-title font-semibold">
        Join a workspace
      </h1>
      <p className="text-small text-text">
        You were invited to a MeetWise workspace. Members can read its meetings and update the tasks
        linked to them.
      </p>
      <Button onClick={() => accept.mutate()} disabled={accept.isPending}>
        {accept.isPending ? 'Joining…' : 'Join workspace'}
      </Button>
      {accept.error && <Alert kind="error">{INVITE_UNUSABLE}</Alert>}
    </section>
  )
}
