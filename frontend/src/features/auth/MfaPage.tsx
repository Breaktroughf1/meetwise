import { useEffect, useState, type FormEvent } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router'
import { Spinner } from '../../components/Spinner'
import { Alert, Button, TextField } from '../../components/ui'
import { message } from '../../lib/messages'
import { supabase } from '../../lib/supabase'
import { AuthLayout } from './AuthLayout'
import { useAuth } from './authContext'

const CODE = /^\d{6}$/

/** RR-5: second step of sign-in for users with two-step verification turned on. */
export function MfaPage() {
  const { session, loading, needsMfa, signOut } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const from = (location.state as { from?: string } | null)?.from ?? '/'
  const [code, setCode] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (session && !needsMfa) navigate(from, { replace: true })
  }, [session, needsMfa, from, navigate])

  if (loading) return <Spinner label="Loading" />
  if (!session) return <Navigate to="/login" replace />

  async function verify(event: FormEvent) {
    event.preventDefault()
    if (!CODE.test(code)) return
    const factor = session?.user.factors?.find((f) => f.factor_type === 'totp' && f.status === 'verified')
    if (!factor) return
    setBusy(true)
    setError(null)
    const { error: err } = await supabase.auth.mfa.challengeAndVerify({ factorId: factor.id, code })
    setBusy(false)
    if (err) {
      setCode('')
      setError(err.status === 429 ? message('E-AUTH-03') : message('E-AUTH-08'))
    }
    // On success the session upgrades to aal2 and the effect above continues to the app.
  }

  return (
    <AuthLayout title="Two-step verification">
      <form onSubmit={(e) => void verify(e)} noValidate className="space-y-4">
        <Alert kind="info">{message('E-AUTH-05')}</Alert>
        {error && <Alert kind="error">{error}</Alert>}
        <TextField
          label="6-digit code"
          inputMode="numeric"
          autoComplete="one-time-code"
          autoFocus
          maxLength={6}
          value={code}
          onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))}
        />
        <Button type="submit" className="w-full" disabled={busy || !CODE.test(code)}>
          {busy ? 'Checking…' : 'Verify'}
        </Button>
      </form>
      <p className="mt-4 text-sm">
        <button
          type="button"
          className="font-medium text-indigo-700 underline"
          onClick={() => void signOut().then(() => navigate('/login', { replace: true }))}
        >
          Sign out
        </button>
      </p>
    </AuthLayout>
  )
}
