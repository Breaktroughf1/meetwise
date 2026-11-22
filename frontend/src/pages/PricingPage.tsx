import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router'
import { Alert, Button } from '../components/ui'
import { useAuth } from '../features/auth/authContext'
import { getWaitlist, joinWaitlist, leaveWaitlist, type WaitlistPlan } from '../lib/api'

type Plan = {
  id: 'free' | WaitlistPlan
  name: string
  price: string
  yearly?: string
  features: string[]
  survey?: boolean
}

// MRD section 5 (pricing hypothesis, tested in the pilot; nothing is charged).
const PLANS: Plan[] = [
  { id: 'free', name: 'Free', price: '₹0', features: ['3 meetings a month', 'Up to 45 minutes each', 'Audio kept 30 days'] },
  {
    id: 'student',
    name: 'Student',
    price: '₹149/month',
    yearly: '₹1,199/year',
    features: ['10 hours a month', 'Meeting history', 'Exports (PDF, Markdown, chat)'],
  },
  { id: 'pro', name: 'Pro', price: '₹399/month', features: ['20 hours a month', 'Speaker labels', 'Priority processing'] },
  {
    id: 'team',
    name: 'Team',
    price: '₹299/seat/month',
    features: ['Shared workspace', 'Shared tasks'],
    survey: true,
  },
]

const PLAN_NAME: Record<WaitlistPlan, string> = { student: 'Student', pro: 'Pro', team: 'Team' }

/** ENG-05: plans from the MRD with a waitlist instead of checkout. */
export function PricingPage() {
  const { session } = useAuth()
  const queryClient = useQueryClient()
  const entry = useQuery({ queryKey: ['waitlist'], queryFn: getWaitlist, enabled: !!session })
  const join = useMutation({
    mutationFn: (v: { plan: WaitlistPlan; billing: 'monthly' | 'yearly' }) => joinWaitlist(v.plan, v.billing),
    onSuccess: (e) => queryClient.setQueryData(['waitlist'], e),
  })
  const leave = useMutation({
    mutationFn: () => leaveWaitlist(),
    onSuccess: () => queryClient.setQueryData(['waitlist'], null),
  })
  const current = entry.data ?? null
  const busy = join.isPending || leave.isPending

  return (
    <main id="main" className="mx-auto max-w-5xl p-6">
      <p className="text-small">
        <Link to="/" className="text-accent underline">
          MeetWise
        </Link>
      </p>
      <h1 className="mt-2 text-title font-semibold">Plans and pricing</h1>
      <p className="mt-1 max-w-2xl text-small text-muted">
        MeetWise is free during the pilot. These are the plans we plan to offer: join the waitlist for the one you
        would buy. Nothing is charged and no payment details are asked for.
      </p>

      {current && (
        <div role="status" className="mt-4 flex flex-wrap items-center gap-3 rounded-md border border-success/40 bg-success-bg px-3 py-2 text-small text-success">
          <span>
            <span aria-hidden="true">✓ </span>
            You're on the waitlist for {PLAN_NAME[current.plan]} ({current.billing}).
          </span>
          <Button type="button" variant="ghost" onClick={() => leave.mutate()} disabled={busy}>
            Leave the waitlist
          </Button>
        </div>
      )}
      {(join.error || leave.error) && <Alert kind="error">{((join.error || leave.error) as Error).message}</Alert>}

      <ul className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {PLANS.map((p) => (
          <li key={p.id} className="flex flex-col rounded-lg border border-border bg-surface p-5">
            <h2 className="text-heading font-semibold">{p.name}</h2>
            <p className="mt-1 text-heading font-semibold">{p.price}</p>
            {p.yearly && <p className="text-small text-muted">or {p.yearly}</p>}
            {p.survey && <p className="mt-1 text-caption text-muted">Later; tell us if your team wants it.</p>}
            <ul className="mt-3 flex-1 space-y-1 text-small text-text">
              {p.features.map((f) => (
                <li key={f}>
                  <span aria-hidden="true">✓ </span>
                  {f}
                </li>
              ))}
            </ul>
            <div className="mt-4 space-y-2">
              {p.id === 'free' ? (
                <p className="text-small text-muted">No waitlist needed.</p>
              ) : !session ? (
                <Link to="/register" className="text-small font-medium text-accent underline">
                  Create an account to join the waitlist
                </Link>
              ) : current?.plan === p.id ? (
                <p className="text-small font-medium text-success">
                  <span aria-hidden="true">✓ </span>On the waitlist
                </p>
              ) : (
                <>
                  <Button
                    type="button"
                    className="w-full"
                    disabled={busy || entry.isLoading}
                    onClick={() => join.mutate({ plan: p.id as WaitlistPlan, billing: 'monthly' })}
                  >
                    {`Join the ${p.name} waitlist${p.yearly ? ' (monthly)' : ''}`}
                  </Button>
                  {p.yearly && (
                    <Button
                      type="button"
                      variant="secondary"
                      className="w-full"
                      disabled={busy || entry.isLoading}
                      onClick={() => join.mutate({ plan: p.id as WaitlistPlan, billing: 'yearly' })}
                    >
                      {`Join the ${p.name} waitlist (yearly)`}
                    </Button>
                  )}
                </>
              )}
            </div>
          </li>
        ))}
      </ul>
      <p className="mt-6 text-caption text-muted">
        Prices in Indian rupees. Plans and prices may change before launch.
      </p>
    </main>
  )
}
