import { useMutation } from '@tanstack/react-query'
import type { LucideIcon } from 'lucide-react'
import { CircleCheck, FileText, Plus } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Link, useNavigate } from 'react-router'
import { Alert, Button, buttonClasses, Icon } from '../../components/ui'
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
    <section aria-labelledby="guide-title" className="rounded-lg bg-surface p-5 shadow-1 sm:p-6">
      <div className="flex items-start justify-between gap-3">
        <h2 id="guide-title" className="text-heading font-semibold">
          Get started with MeetWise
        </h2>
        <Button type="button" variant="ghost" size="sm" onClick={hide}>
          Hide this guide
        </Button>
      </div>
      <ol className="mt-4 grid gap-5 sm:grid-cols-3 sm:gap-6">
        <Step n={1} icon={FileText} title="Explore a sample meeting">
          <p>See notes, decisions and action items, each with the line it came from.</p>
          <Button type="button" className="mt-3" onClick={() => sample.mutate()} loading={sample.isPending}>
            {sample.isPending ? 'Opening…' : 'Open the sample meeting'}
          </Button>
        </Step>
        <Step n={2} icon={Plus} title="Add your own meeting">
          <p>Upload a recording or transcript, paste text, or record in the browser.</p>
          <Link to="/meetings/new" className={buttonClasses('secondary', 'md', 'mt-3')}>
            New meeting
          </Link>
        </Step>
        <Step n={3} icon={CircleCheck} title="Check and confirm">
          <p>
            AI can be wrong: confirm each action item, owner and due date, or fix it. Items marked Needs review had no
            clear evidence.
          </p>
        </Step>
      </ol>
      {sample.error && (
        <div className="mt-4">
          <Alert kind="error">{(sample.error as Error).message}</Alert>
        </div>
      )}
    </section>
  )
}

function Step({ n, icon, title, children }: { n: number; icon: LucideIcon; title: string; children: ReactNode }) {
  return (
    <li className="flex gap-3 sm:block">
      <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-accent/10 text-accent">
        <Icon as={icon} size="sm" />
      </span>
      <div className="sm:mt-3">
        <p className="font-medium">
          {n}. {title}
        </p>
        <div className="mt-1 text-small text-muted">{children}</div>
      </div>
    </li>
  )
}
