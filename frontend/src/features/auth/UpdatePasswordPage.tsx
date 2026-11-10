import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate } from 'react-router'
import { z } from 'zod'
import { Spinner } from '../../components/Spinner'
import { Alert, Button, TextField } from '../../components/ui'
import { message, PASSWORD_CHANGED_KEY, RESET_LINK_INVALID } from '../../lib/messages'
import { supabase } from '../../lib/supabase'
import { AuthLayout } from './AuthLayout'
import { useAuth } from './authContext'
import { isBreachedPassword } from './mfa'

const schema = z
  .object({
    password: z.string().min(10, 'Use at least 10 characters.'),
    confirm: z.string(),
  })
  .refine((v) => v.password === v.confirm, { path: ['confirm'], message: "Passwords don't match." })

/** Reached from the reset email: the link signs the user in with a recovery session. */
export function UpdatePasswordPage() {
  const { session, loading } = useAuth()
  const navigate = useNavigate()
  // GoTrue reports used or expired links in the URL fragment (e.g. error_code=otp_expired).
  const [linkError] = useState(() => new URLSearchParams(window.location.hash.slice(1)).has('error_code'))
  const [error, setError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting, isValid },
  } = useForm<{ password: string; confirm: string }>({ resolver: zodResolver(schema), mode: 'onChange' })

  const onSubmit = handleSubmit(async ({ password }) => {
    setError(null)
    const { error: err } = await supabase.auth.updateUser({ password })
    if (err) {
      setError(
        err.status === 429
          ? message('E-AUTH-03')
          : isBreachedPassword(err)
            ? message('E-AUTH-06')
            : message('E-GEN-03'),
      )
      return
    }
    // Revoke every session (including any held by someone who knew the old password).
    await supabase.auth.signOut({ scope: 'global' })
    try {
      sessionStorage.setItem(PASSWORD_CHANGED_KEY, '1')
    } catch {
      /* storage unavailable */
    }
    navigate('/login', { replace: true })
  })

  if (loading) return <Spinner label="Checking your link" />
  if (!session || linkError)
    return (
      <AuthLayout title="Choose a new password">
        <Alert kind="error">{RESET_LINK_INVALID}</Alert>
        <p className="mt-4 text-sm">
          <Link to="/reset" className="font-medium text-indigo-700 underline">
            Request a new link
          </Link>
        </p>
      </AuthLayout>
    )

  return (
    <AuthLayout title="Choose a new password">
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        {error && <Alert kind="error">{error}</Alert>}
        <TextField
          label="New password"
          type="password"
          autoComplete="new-password"
          hint="At least 10 characters."
          error={errors.password?.message}
          {...register('password', { deps: ['confirm'] })}
        />
        <TextField
          label="Confirm new password"
          type="password"
          autoComplete="new-password"
          error={errors.confirm?.message}
          {...register('confirm')}
        />
        <Button type="submit" className="w-full" disabled={!isValid || isSubmitting}>
          {isSubmitting ? 'Saving…' : 'Change password'}
        </Button>
      </form>
    </AuthLayout>
  )
}
