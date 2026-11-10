import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router'
import { z } from 'zod'
import { Alert, Button, TextField } from '../../components/ui'
import { message, RESET_SENT } from '../../lib/messages'
import { supabase } from '../../lib/supabase'
import { AuthLayout } from './AuthLayout'

const schema = z.object({ email: z.email('Enter a valid email address.') })

/** S-01 reset (AUTH-03): request a reset link. The message never reveals whether an account exists. */
export function ResetPage() {
  const [notice, setNotice] = useState<{ kind: 'error' | 'info'; text: string } | null>(null)
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting, isValid },
  } = useForm<{ email: string }>({ resolver: zodResolver(schema), mode: 'onChange' })

  const onSubmit = handleSubmit(async ({ email }) => {
    const { error } = await supabase.auth.resetPasswordForEmail(email, {
      redirectTo: `${window.location.origin}/reset/update`,
    })
    setNotice(
      error?.status === 429
        ? { kind: 'error', text: message('E-AUTH-03') }
        : { kind: 'info', text: RESET_SENT },
    )
  })

  return (
    <AuthLayout title="Reset your password">
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        {notice && <Alert kind={notice.kind}>{notice.text}</Alert>}
        <TextField label="Email" type="email" autoComplete="email" error={errors.email?.message} {...register('email')} />
        <Button type="submit" className="w-full" disabled={!isValid || isSubmitting}>
          {isSubmitting ? 'Sending…' : 'Send reset link'}
        </Button>
      </form>
      <p className="mt-4 text-sm text-slate-600">
        <Link to="/login" className="font-medium text-indigo-700 underline">
          Back to sign in
        </Link>
      </p>
    </AuthLayout>
  )
}
