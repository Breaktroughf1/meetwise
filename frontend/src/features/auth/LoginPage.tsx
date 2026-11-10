import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useLocation, useNavigate } from 'react-router'
import { z } from 'zod'
import { Alert, Button, TextField } from '../../components/ui'
import { message, SIGNUP_SUCCESS } from '../../lib/messages'
import { SESSION_EXPIRED_KEY } from '../../lib/api'
import { supabase } from '../../lib/supabase'
import { AuthLayout } from './AuthLayout'
import { signInErrorMessage } from './authErrors'

const schema = z.object({
  email: z.email('Enter a valid email address.'),
  password: z.string().min(1, 'Enter your password.'),
})
type FormValues = z.infer<typeof schema>

export function LoginPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const [error, setError] = useState<string | null>(null)
  const [expired] = useState(() => {
    try {
      const flag = sessionStorage.getItem(SESSION_EXPIRED_KEY) === '1'
      sessionStorage.removeItem(SESSION_EXPIRED_KEY)
      return flag
    } catch {
      return false
    }
  })
  const [unverified, setUnverified] = useState<string | null>(null)
  const [resent, setResent] = useState(false)
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting, isValid },
  } = useForm<FormValues>({ resolver: zodResolver(schema), mode: 'onChange' })

  const onSubmit = handleSubmit(async (values) => {
    setError(null)
    setUnverified(null)
    setResent(false)
    const { error: err } = await supabase.auth.signInWithPassword(values)
    if (err) {
      setError(signInErrorMessage(err))
      if (err.code === 'email_not_confirmed') setUnverified(values.email)
      return
    }
    const from = (location.state as { from?: string } | null)?.from ?? '/'
    navigate(from, { replace: true })
  })

  async function resend() {
    if (!unverified) return
    const { error: err } = await supabase.auth.resend({
      type: 'signup',
      email: unverified,
      options: { emailRedirectTo: window.location.origin },
    })
    if (err?.status === 429) {
      setError(message('E-AUTH-03'))
      return
    }
    setError(null)
    setResent(true) // neutral message either way (no account enumeration)
  }

  return (
    <AuthLayout title="Sign in">
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        {expired && !error && <Alert kind="info">{message('E-AUTH-04')}</Alert>}
        {error && <Alert kind="error">{error}</Alert>}
        {unverified && !resent && (
          <Button variant="secondary" onClick={() => void resend()}>
            Resend link
          </Button>
        )}
        {resent && <Alert kind="info">{SIGNUP_SUCCESS}</Alert>}
        <TextField label="Email" type="email" autoComplete="email" error={errors.email?.message} {...register('email')} />
        <TextField
          label="Password"
          type="password"
          autoComplete="current-password"
          error={errors.password?.message}
          {...register('password')}
        />
        <Button type="submit" className="w-full" disabled={!isValid || isSubmitting}>
          {isSubmitting ? 'Signing in…' : 'Sign in'}
        </Button>
      </form>
      <p className="mt-4 text-sm text-slate-600">
        New to MeetWise?{' '}
        <Link to="/register" className="font-medium text-indigo-700 underline">
          Create an account
        </Link>
      </p>
    </AuthLayout>
  )
}
