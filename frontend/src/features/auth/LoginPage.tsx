import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm, useWatch } from 'react-hook-form'
import { Link, useLocation, useNavigate } from 'react-router'
import { z } from 'zod'
import { Alert, Button, Checkbox, RequirementHint, TextField } from '../../components/ui'
import { GoogleSignIn } from './GoogleSignIn'
import {
  ACCOUNT_DELETED,
  ACCOUNT_DELETED_KEY,
  message,
  PASSWORD_CHANGED,
  PASSWORD_CHANGED_KEY,
  SIGNUP_SUCCESS,
} from '../../lib/messages'
import { SESSION_EXPIRED_KEY } from '../../lib/api'
import { keepSignedIn, setKeepSignedIn } from '../../lib/authStorage'
import { supabase } from '../../lib/supabase'
import { AuthLayout } from './AuthLayout'
import { signInErrorMessage } from './authErrors'
import { IDLE_SIGNED_OUT_KEY } from './useIdleSignOut'

const schema = z.object({
  email: z.email('Enter a valid email address.'),
  password: z.string().min(1, 'Enter your password.'),
  keep: z.boolean(),
})
type FormValues = z.infer<typeof schema>

/** Read and clear a one-time flag left by the previous page (session expired, account deleted). */
function takeFlag(key: string): boolean {
  try {
    const flag = sessionStorage.getItem(key) === '1'
    sessionStorage.removeItem(key)
    return flag
  } catch {
    return false
  }
}

export function LoginPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const [error, setError] = useState<string | null>(null)
  const [expired] = useState(() => takeFlag(SESSION_EXPIRED_KEY))
  const [deleted] = useState(() => takeFlag(ACCOUNT_DELETED_KEY))
  const [changed] = useState(() => takeFlag(PASSWORD_CHANGED_KEY))
  const [idle] = useState(() => takeFlag(IDLE_SIGNED_OUT_KEY))
  const [unverified, setUnverified] = useState<string | null>(null)
  const [resent, setResent] = useState(false)
  const {
    register,
    handleSubmit,
    control,
    formState: { errors, isSubmitting, isValid },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    mode: 'onChange',
    defaultValues: { keep: keepSignedIn() },
  })
  const [emailValue, passwordValue] = useWatch({ control, name: ['email', 'password'] })

  const onSubmit = handleSubmit(async (values) => {
    setError(null)
    setUnverified(null)
    setResent(false)
    setKeepSignedIn(values.keep) // decides where supabase-js stores the new session
    const { error: err } = await supabase.auth.signInWithPassword({ email: values.email, password: values.password })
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
        {deleted && !error && <Alert kind="info">{ACCOUNT_DELETED}</Alert>}
        {changed && !error && <Alert kind="info">{PASSWORD_CHANGED}</Alert>}
        {expired && !error && <Alert kind="info">{message('E-AUTH-04')}</Alert>}
        {idle && !error && <Alert kind="info">{message('E-AUTH-07')}</Alert>}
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
        <Checkbox
          label="Keep me signed in on this device"
          hint="Leave unticked on shared computers: you are signed out when you close the tab or after 30 minutes without activity."
          {...register('keep')}
        />
        <div>
          <Button
            type="submit"
            className="w-full"
            disabled={!isValid || isSubmitting}
            aria-describedby={!isValid ? 'signin-missing' : undefined}
          >
            {isSubmitting ? 'Signing in…' : 'Sign in'}
          </Button>
          {!isSubmitting && (
            <RequirementHint
              id="signin-missing"
              missing={[
                ...(!/^\S+@\S+\.\S+$/.test(emailValue ?? '') ? ['enter your email'] : []),
                ...(!passwordValue ? ['enter your password'] : []),
              ]}
            />
          )}
        </div>
      </form>
      <GoogleSignIn />
      <div className="mt-6 flex flex-wrap items-center justify-between gap-x-4 gap-y-1 border-t border-border pt-4 text-small">
        <Link to="/reset" className="inline-flex min-h-11 items-center font-medium text-accent underline underline-offset-2">
          Forgot password?
        </Link>
        <p className="text-muted">
          New to MeetWise?{' '}
          <Link to="/register" className="inline-flex min-h-11 items-center font-medium text-accent underline underline-offset-2">
            Create an account
          </Link>
        </p>
      </div>
    </AuthLayout>
  )
}
