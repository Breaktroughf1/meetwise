import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, Clock, Copy, Link2 } from 'lucide-react'
import { useId, useState } from 'react'
import { Alert, Button, Dialog, Icon, SelectField, TextField } from '../../components/ui'
import { createShareLink, listShareLinks, revokeShareLink } from '../../lib/api'
import { formatDate } from '../../lib/dates'

export const SHARE_HELP =
  'Anyone with the link can read these notes until it expires: no account needed. The transcript and audio are never shared.'

/** EXP-04: create (1, 7 or 30 days), copy and turn off read-only links to the notes. */
export function ShareDialog({ meetingId, onClose }: { meetingId: string; onClose: () => void }) {
  const id = useId()
  const queryClient = useQueryClient()
  const [days, setDays] = useState<1 | 7 | 30>(7)
  const [link, setLink] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)
  const links = useQuery({ queryKey: ['share-links', meetingId], queryFn: () => listShareLinks(meetingId) })
  const refresh = () => void queryClient.invalidateQueries({ queryKey: ['share-links', meetingId] })
  const create = useMutation({
    mutationFn: () => createShareLink(meetingId, days),
    onSuccess: (l) => {
      setLink(`${window.location.origin}/s/${l.token}`)
      setCopied(false)
      refresh()
    },
  })
  const revoke = useMutation({ mutationFn: (linkId: string) => revokeShareLink(meetingId, linkId), onSuccess: refresh })
  return (
    <Dialog title="Share read-only notes" description={SHARE_HELP} onClose={onClose} closeLabel="Close sharing">
      <div className="space-y-5">
        <div className="flex flex-wrap items-end gap-3">
          <SelectField
            id={`${id}-days`}
            label="Link expires after"
            className="w-44"
            value={days}
            onChange={(e) => setDays(Number(e.target.value) as 1 | 7 | 30)}
          >
            <option value={1}>1 day</option>
            <option value={7}>7 days</option>
            <option value={30}>30 days</option>
          </SelectField>
          <Button icon={Link2} onClick={() => create.mutate()} loading={create.isPending}>
            Create link
          </Button>
        </div>
        {link && (
          <div className="rounded-md bg-sunken p-4">
            <TextField
              id={`${id}-link`}
              label="Share link"
              readOnly
              value={link}
              onFocus={(e) => e.currentTarget.select()}
              trailing={
                <Button
                  variant="secondary"
                  icon={copied ? Check : Copy}
                  onClick={() => void navigator.clipboard.writeText(link).then(() => setCopied(true), () => setCopied(false))}
                >
                  Copy link
                </Button>
              }
            />
            <p role="status" aria-live="polite" className="mt-1.5 min-h-5 text-small font-medium text-success">
              {copied ? 'Link copied' : ''}
            </p>
          </div>
        )}
        {(links.data?.length ?? 0) > 0 && (
          <section aria-labelledby={`${id}-active`}>
            <h3 id={`${id}-active`} className="text-small font-semibold">
              Active links
            </h3>
            <ul className="mt-1 divide-y divide-border text-small">
              {links.data!.map((l) => (
                <li key={l.id} className="flex items-center justify-between gap-3 py-1.5">
                  <span className="inline-flex items-center gap-1.5 text-muted">
                    <Icon as={Clock} size="sm" />
                    Expires {formatDate(l.expires_at.slice(0, 10))}
                  </span>
                  <Button
                    variant="danger-quiet"
                    size="sm"
                    onClick={() => revoke.mutate(l.id)}
                    aria-label={`Turn off link expiring ${formatDate(l.expires_at.slice(0, 10))}`}
                  >
                    Turn off
                  </Button>
                </li>
              ))}
            </ul>
          </section>
        )}
        {(create.error ?? revoke.error) && <Alert kind="error">{((create.error ?? revoke.error) as Error).message}</Alert>}
      </div>
    </Dialog>
  )
}
