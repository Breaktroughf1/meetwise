import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { Alert, Button } from '../../components/ui'
import { openSampleMeeting } from '../../lib/api'

const HIDDEN_KEY = 'meetwise.guideHidden'

function isHidden(): boolean {
  try {
    return localStorage.getItem(HIDDEN_KEY) === '1'
  } catch {
    return false
  }
}

/** ENG-04 first-run guide on the dashboard (shown until the user has their own meeting). */
export function GettingStarted() {
  const navigate = useNavigate()
  const [hidden, setHidden] = useState(isHidden)
  const sample = useMutation({
    mutationFn: () => openSampleMeeting(),
    onSuccess: ({ id }) => navigate(`/meetings/${id}`),
  })
  if (hidden) return null

  const hide = () => {
    try {
      localStorage.setItem(HIDDEN_KEY, '1')
    } catch {
      /* the guide simply shows again next time */
    }
    setHidden(true)
  }

  return (
    <section aria-labelledby="guide-title" className="rounded-lg border border-accent/40 bg-accent/10 p-5">
      <div className="flex items-start justify-between gap-3">
        <h2 id="guide-title" className="text-heading font-semibold">
          Get started with MeetWise
        </h2>
        <Button type="button" variant="ghost" onClick={hide}>
          Hide this guide
        </Button>
      </div>
      <ol className="mt-3 grid gap-4 sm:grid-cols-3">
        <li className="rounded-lg bg-surface p-4">
          <p className="font-medium">1. Explore a sample meeting</p>
          <p className="mt-1 text-small text-muted">
            See notes, decisions and action items, each with the line it came from.
          </p>
          <Button type="button" className="mt-3" onClick={() => sample.mutate()} disabled={sample.isPending}>
            {sample.isPending ? 'Opening…' : 'Open the sample meeting'}
          </Button>
        </li>
        <li className="rounded-lg bg-surface p-4">
          <p className="font-medium">2. Add your own meeting</p>
          <p className="mt-1 text-small text-muted">
            Upload a recording or transcript, paste text, or record in the browser.
          </p>
          <Link
            to="/meetings/new"
            className="mt-3 inline-block rounded-md border border-border-strong px-3 py-2 text-small font-medium text-text hover:bg-sunken"
          >
            New meeting
          </Link>
        </li>
        <li className="rounded-lg bg-surface p-4">
          <p className="font-medium">3. Check and confirm</p>
          <p className="mt-1 text-small text-muted">
            AI can be wrong: confirm each action item, owner and due date, or fix it. Items marked Needs review
            had no clear evidence.
          </p>
        </li>
      </ol>
      {sample.error && <Alert kind="error">{(sample.error as Error).message}</Alert>}
    </section>
  )
}
