import { Check } from 'lucide-react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router'
import { Alert, Button, Icon, Notice, PublicLayout, SuccessText, cx } from '../components/ui'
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
    <PublicLayout width="max-w-5xl">
      <h1 className="text-display font-semibold">Plans and pricing</h1>
      <p className="mt-2 max-w-2xl text-muted">
        MeetWise is free during the pilot. These are the plans we plan to offer: join the waitlist for the one you
        would buy. Nothing is charged and no payment details are asked for.
      </p>

      {current && (
        <div className="mt-6">
          <Notice
            tone="success"
            title={`You're on the waitlist for ${PLAN_NAME[current.plan]} (${current.billing}).`}
            action={
              <Button type="button" variant="secondary" size="sm" onClick={() => leave.mutate()} disabled={busy}>
                Leave the waitlist
              </Button>
            }
          />
        </div>
      )}
      {(join.error || leave.error) && (
        <div className="mt-4">
          <Alert kind="error">{((join.error || leave.error) as Error).message}</Alert>
        </div>
      )}

      <ul className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {PLANS.map((p) => (
          <li key={p.id} className={cx('flex flex-col rounded-lg bg-surface p-5 shadow-1', current?.plan === p.id && 'ring-2 ring-success')}>
            <h2 className="text-heading font-semibold">{p.name}</h2>
            <p className="mt-2 text-title font-semibold tabular-nums">{p.price}</p>
            {p.yearly && <p className="text-small text-muted">or {p.yearly}</p>}
            {p.survey && <p className="mt-1 text-caption text-muted">Later; tell us if your team wants it.</p>}
            <ul className="mt-4 flex-1 space-y-2 text-small text-text">
              {p.features.map((f) => (
                <li key={f} className="flex items-start gap-2">
                  <Icon as={Check} size="sm" className="mt-0.5 text-success" />
                  {f}
                </li>
              ))}
            </ul>
            <div className="mt-5 space-y-2">
              {p.id === 'free' ? (
                <p className="text-small text-muted">No waitlist needed.</p>
              ) : !session ? (
                <Link to="/register" className="inline-flex min-h-11 items-center text-small font-medium text-accent underline underline-offset-2">
                  Create an account to join the waitlist
                </Link>
              ) : current?.plan === p.id ? (
                <SuccessText>On the waitlist</SuccessText>
              ) : (
                <>
                  <Button
                    type="button"
                    className="w-full whitespace-normal py-2 text-center"
                    disabled={busy || entry.isLoading}
                    onClick={() => join.mutate({ plan: p.id as WaitlistPlan, billing: 'monthly' })}
                  >
                    {`Join the ${p.name} waitlist${p.yearly ? ' (monthly)' : ''}`}
                  </Button>
                  {p.yearly && (
                    <Button
                      type="button"
                      variant="secondary"
                      className="w-full whitespace-normal py-2 text-center"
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
      <p className="mt-8 text-caption text-muted">
        Prices in Indian rupees. Plans and prices may change before launch.
      </p>
    </PublicLayout>
  )
}
