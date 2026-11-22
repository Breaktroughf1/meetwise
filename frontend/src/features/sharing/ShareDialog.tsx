import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useId, useRef, useState } from 'react'
import { Alert, Button } from '../../components/ui'
import { createShareLink, listShareLinks, revokeShareLink } from '../../lib/api'
import { formatDate } from '../../lib/dates'

export const SHARE_HELP =
  'Anyone with the link can read these notes until it expires: no account needed. The transcript and audio are never shared.'

/** EXP-04: create (1, 7 or 30 days), copy and turn off read-only links to the notes. */
export function ShareDialog({ meetingId, onClose }: { meetingId: string; onClose: () => void }) {
  const id = useId()
  const queryClient = useQueryClient()
  const closeRef = useRef<HTMLButtonElement>(null)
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
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null
    closeRef.current?.focus()
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('keydown', onKey)
      previous?.focus?.()
    }
  }, [onClose])
  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-scrim p-4" onClick={onClose}>
      <div role="dialog" aria-modal="true" aria-labelledby={`${id}-t`} onClick={(e) => e.stopPropagation()} className="w-full max-w-lg rounded-lg bg-surface p-5 shadow-3">
        <div className="flex items-center justify-between">
          <h2 id={`${id}-t`} className="text-heading font-semibold">
            Share read-only notes
          </h2>
          <Button ref={closeRef} variant="ghost" onClick={onClose} aria-label="Close sharing">
            <span aria-hidden="true">✕</span>
          </Button>
        </div>
        <p className="mt-2 text-small text-text">{SHARE_HELP}</p>
        <div className="mt-3 flex flex-wrap items-end gap-3">
          <div>
            <label htmlFor={`${id}-days`} className="block text-small font-medium">
              Link expires after
            </label>
            <select
              id={`${id}-days`}
              value={days}
              onChange={(e) => setDays(Number(e.target.value) as 1 | 7 | 30)}
              className="mt-1 rounded-md border border-border-strong bg-surface px-3 py-2 text-small"
            >
              <option value={1}>1 day</option>
              <option value={7}>7 days</option>
              <option value={30}>30 days</option>
            </select>
          </div>
          <Button onClick={() => create.mutate()} disabled={create.isPending}>
            Create link
          </Button>
        </div>
        {link && (
          <div className="mt-3 rounded-md border border-border bg-sunken p-3">
            <label htmlFor={`${id}-link`} className="block text-small font-medium">
              Share link
            </label>
            <input id={`${id}-link`} readOnly value={link} onFocus={(e) => e.currentTarget.select()} className="mt-1 block w-full rounded-md border border-border-strong px-3 py-2 text-small" />
            <Button
              variant="secondary"
              className="mt-2"
              onClick={() => void navigator.clipboard.writeText(link).then(() => setCopied(true), () => setCopied(false))}
            >
              Copy link
            </Button>
            <span role="status" aria-live="polite" className="ml-2 text-small">
              {copied ? 'Link copied' : ''}
            </span>
          </div>
        )}
        {(links.data?.length ?? 0) > 0 && (
          <>
            <h3 className="mt-4 text-small font-semibold">Active links</h3>
            <ul className="mt-1 divide-y divide-border text-small">
              {links.data!.map((l) => (
                <li key={l.id} className="flex items-center justify-between py-2">
                  <span>Expires {formatDate(l.expires_at.slice(0, 10))}</span>
                  <Button variant="ghost" className="px-2 py-1" onClick={() => revoke.mutate(l.id)} aria-label={`Turn off link expiring ${formatDate(l.expires_at.slice(0, 10))}`}>
                    Turn off
                  </Button>
                </li>
              ))}
            </ul>
          </>
        )}
        {(create.error ?? revoke.error) && <Alert kind="error">{((create.error ?? revoke.error) as Error).message}</Alert>}
      </div>
    </div>
  )
}
