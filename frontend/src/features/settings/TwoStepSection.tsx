import { CircleCheck, ShieldCheck } from 'lucide-react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Alert, Button, Icon, TextField } from '../../components/ui'
import { message } from '../../lib/messages'
import { supabase } from '../../lib/supabase'

type Enrollment = { factorId: string; qr: string; secret: string }
const CODE = /^\d{6}$/

/** RR-5: TOTP two-step verification (authenticator app) — set up and turn off. */
export function TwoStepSection() {
  const queryClient = useQueryClient()
  const factors = useQuery({
    queryKey: ['mfa-factors'],
    queryFn: async () => {
      const { data, error } = await supabase.auth.mfa.listFactors()
      if (error) throw error
      return data.all
    },
  })
  const [enrollment, setEnrollment] = useState<Enrollment | null>(null)
  const [code, setCode] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const verified = (factors.data ?? []).find((f) => f.factor_type === 'totp' && f.status === 'verified')

  async function refresh() {
    await queryClient.invalidateQueries({ queryKey: ['mfa-factors'] })
  }

  async function start() {
    setBusy(true)
    setError(null)
    setNotice(null)
    // Drop abandoned set-ups first (they were never confirmed with a code).
    for (const f of factors.data ?? []) {
      if (f.status !== 'verified') await supabase.auth.mfa.unenroll({ factorId: f.id })
    }
    const { data, error: err } = await supabase.auth.mfa.enroll({
      factorType: 'totp',
      friendlyName: `Authenticator app ${new Date().toISOString().slice(0, 10)}`,
    })
    setBusy(false)
    if (err || !data) {
      setError(message('E-GEN-04'))
      return
    }
    setEnrollment({ factorId: data.id, qr: data.totp.qr_code, secret: data.totp.secret })
  }

  async function confirm(event: FormEvent) {
    event.preventDefault()
    if (!enrollment || !CODE.test(code)) return
    setBusy(true)
    setError(null)
    const { error: err } = await supabase.auth.mfa.challengeAndVerify({ factorId: enrollment.factorId, code })
    setBusy(false)
    if (err) {
      setError(message('E-AUTH-08'))
      return
    }
    setEnrollment(null)
    setCode('')
    setNotice('Two-step verification is on. You will be asked for a code each time you sign in.')
    await refresh()
  }

  async function turnOff() {
    if (!verified) return
    setBusy(true)
    setError(null)
    const { error: err } = await supabase.auth.mfa.unenroll({ factorId: verified.id })
    if (!err) await supabase.auth.refreshSession() // new token without the second factor
    setBusy(false)
    if (err) {
      setError(message('E-GEN-04'))
      return
    }
    setNotice('Two-step verification is off.')
    await refresh()
  }

  return (
    <section aria-labelledby="mfa-title" className="rounded-lg bg-surface p-5 shadow-1 sm:p-6">
      <h2 id="mfa-title" className="text-heading font-semibold">
        Two-step verification
      </h2>
      <p className="mt-1 text-small text-muted">
        Ask for a 6-digit code from an authenticator app (for example Google Authenticator, Microsoft
        Authenticator or 1Password) when you sign in.
      </p>
      <div className="mt-4 space-y-3">
        {notice && <Alert kind="info">{notice}</Alert>}
        {error && <Alert kind="error">{error}</Alert>}
        {factors.isPending ? (
          <p className="text-small text-muted">Loading…</p>
        ) : verified ? (
          <>
            <p className="text-small">
              <Icon as={CircleCheck} size="sm" className="mr-1 inline align-[-3px] text-success" />Status: <strong>On</strong>
            </p>
            <Button variant="secondary" disabled={busy} onClick={() => void turnOff()}>
              Turn off two-step verification
            </Button>
          </>
        ) : enrollment ? (
          <form onSubmit={(e) => void confirm(e)} className="space-y-3">
            <p className="text-small">1. Scan this QR code with your authenticator app.</p>
            <img src={enrollment.qr} alt="QR code for your authenticator app" className="h-44 w-44 rounded-sm border" />
            <p className="text-small">
              Can't scan it? Enter this key instead:{' '}
              <code className="break-all rounded-sm bg-sunken px-1 py-0.5">{enrollment.secret}</code>
            </p>
            <TextField
              label="2. Enter the 6-digit code from the app"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))}
            />
            <div className="flex gap-2">
              <Button type="submit" disabled={busy || !CODE.test(code)}>
                Turn on
              </Button>
              <Button variant="secondary" onClick={() => setEnrollment(null)}>
                Cancel
              </Button>
            </div>
          </form>
        ) : (
          <>
            <p className="text-small">Status: Off</p>
            <Button variant="secondary" icon={ShieldCheck} loading={busy} onClick={() => void start()}>
              Set up two-step verification
            </Button>
          </>
        )}
      </div>
    </section>
  )
}
