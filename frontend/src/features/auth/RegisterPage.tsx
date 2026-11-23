import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm, useWatch } from 'react-hook-form'
import { Link, useNavigate } from 'react-router'
import { z } from 'zod'
import { Alert, Button, Checkbox, RequirementHint, TextField } from '../../components/ui'
import { GoogleSignIn } from './GoogleSignIn'
import { message, PRIVACY_NOTICE_VERSION, SIGNUP_SUCCESS } from '../../lib/messages'
import { setKeepSignedIn } from '../../lib/authStorage'
import { supabase } from '../../lib/supabase'
import { AuthLayout } from './AuthLayout'
import { isBreachedPassword } from './mfa'

export const registerSchema = z
  .object({
    name: z
      .string()
      .transform((v) => v.split(/\s+/).filter(Boolean).join(' '))
      .pipe(z.string().min(1, 'Enter your name.').max(80, 'Use 80 characters or fewer.')),
    email: z.email('Enter a valid email address.'),
    password: z.string().min(10, 'Use at least 10 characters.'),
    confirm: z.string(),
    adult: z.literal(true, { error: 'You must be 18 or older to use MeetWise.' }),
    privacy: z.literal(true, { error: 'Please confirm you have read the Privacy Notice.' }),
  })
  .refine((v) => v.password === v.confirm, {
    path: ['confirm'],
    message: "Passwords don't match.",
    // Show the mismatch as soon as both fields are filled, even if other fields are still invalid.
    when: (p) => {
      const v = p.value as { password?: unknown; confirm?: unknown }
      return typeof v.password === 'string' && typeof v.confirm === 'string' && v.confirm !== ''
    },
  })

type FormValues = z.input<typeof registerSchema>

export function RegisterPage() {
  const navigate = useNavigate()
  const [showPassword, setShowPassword] = useState(false)
  const [notice, setNotice] = useState<{ kind: 'error' | 'info'; text: string } | null>(null)
  const {
    register,
    handleSubmit,
    control,
    formState: { errors, isSubmitting, isValid },
  } = useForm<FormValues, unknown, z.output<typeof registerSchema>>({ resolver: zodResolver(registerSchema), mode: 'onChange' })
  const [nameValue, emailValue, passwordValue, confirmValue, adultValue, privacyValue] = useWatch({ control, name: ['name', 'email', 'password', 'confirm', 'adult', 'privacy'] })

  const onSubmit = handleSubmit(async (values) => {
    setNotice(null)
    setKeepSignedIn(false) // a new account starts with a tab-scoped session
    const { data, error } = await supabase.auth.signUp({
      email: values.email,
      password: values.password,
      options: {
        data: { adult_confirmed: true, privacy_notice_version: PRIVACY_NOTICE_VERSION, display_name: values.name },
        emailRedirectTo: window.location.origin, // used when email confirmation is on (R-4)
      },
    })
    if (error?.status === 429) {
      setNotice({ kind: 'error', text: message('E-AUTH-03') })
      return
    }
    if (isBreachedPassword(error)) {
      setNotice({ kind: 'error', text: message('E-AUTH-06') })
      return
    }
    if (data.session) {
      navigate('/', { replace: true })
      return
    }
    // Same neutral message for success-pending-verification and duplicate emails (no enumeration).
    setNotice({ kind: 'info', text: SIGNUP_SUCCESS })
  })

  return (
    <AuthLayout title="Create your account">
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        {notice && <Alert kind={notice.kind}>{notice.text}</Alert>}
        <TextField
          label="Your name"
          autoComplete="name"
          maxLength={80}
          hint="The name people use for you in meetings. Tasks given to that name show under Tasks › Assigned to me."
          error={errors.name?.message}
          {...register('name')}
        />
        <TextField label="Email" type="email" autoComplete="email" error={errors.email?.message} {...register('email')} />
        <TextField
          label="Password"
          type={showPassword ? 'text' : 'password'}
          autoComplete="new-password"
          hint="At least 10 characters."
          error={errors.password?.message}
          trailing={
            <Button
              variant="secondary"
              aria-pressed={showPassword}
              onClick={() => setShowPassword((s) => !s)}
            >
              {showPassword ? 'Hide' : 'Show'}
            </Button>
          }
          {...register('password', { deps: ['confirm'] })}
        />
        <TextField
          label="Confirm password"
          type={showPassword ? 'text' : 'password'}
          autoComplete="new-password"
          error={errors.confirm?.message}
          {...register('confirm')}
        />
        <Checkbox label="I am 18 or older" error={errors.adult?.message} {...register('adult')} />
        <Checkbox
          label={
            <>
              I have read the{' '}
              <Link to="/privacy" target="_blank" rel="noopener noreferrer" className="text-accent underline">
                Privacy Notice
              </Link>
            </>
          }
          error={errors.privacy?.message}
          {...register('privacy')}
        />
        <p className="text-caption text-muted">
          By creating an account you agree to the{' '}
          <Link to="/terms" target="_blank" rel="noopener noreferrer" className="text-accent underline">
            Terms of use
          </Link>
          .
        </p>
        <div>
          <Button
            type="submit"
            className="w-full"
            disabled={!isValid || isSubmitting}
            aria-describedby={!isValid ? 'register-missing' : undefined}
          >
            {isSubmitting ? 'Creating account…' : 'Create account'}
          </Button>
          {!isSubmitting && (
            <RequirementHint
              id="register-missing"
              missing={[
                ...(!(nameValue ?? '').trim() ? ['enter your name'] : []),
                ...(!/^\S+@\S+\.\S+$/.test(emailValue ?? '') ? ['enter your email'] : []),
                ...((passwordValue ?? '').length < 10 ? ['choose a password of 10 or more characters'] : []),
                ...((passwordValue ?? '').length >= 10 && confirmValue !== passwordValue ? ['repeat the same password'] : []),
                ...(!adultValue ? ['confirm you are 18 or older'] : []),
                ...(!privacyValue ? ['confirm you have read the Privacy Notice'] : []),
              ]}
            />
          )}
        </div>
      </form>
      <GoogleSignIn />
      <p className="mt-6 border-t border-border pt-4 text-small text-muted">
        Already have an account?{' '}
        <Link to="/login" className="inline-flex min-h-11 items-center font-medium text-accent underline underline-offset-2">
          Sign in
        </Link>
      </p>
    </AuthLayout>
  )
}
