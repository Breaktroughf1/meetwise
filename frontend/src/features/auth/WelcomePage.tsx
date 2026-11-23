import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { Alert, Button, Checkbox, TextField } from '../../components/ui'
import { completeOnboarding, updateMe } from '../../lib/api'
import { message, PRIVACY_NOTICE_VERSION } from '../../lib/messages'
import { useAuth } from './authContext'

/** AUTH-06: first sign-in with Google. The same confirmations as the sign-up form (FSD S-01)
 * before a profile exists; until then the API answers E-AUTH-09. */
export function WelcomePage() {
  const navigate = useNavigate()
  const { session } = useAuth()
  const meta = session?.user.user_metadata as { full_name?: unknown; name?: unknown } | undefined
  const fromGoogle = [meta?.full_name, meta?.name].find((v): v is string => typeof v === 'string') ?? ''
  const [name, setName] = useState(fromGoogle.slice(0, 80))
  const [adult, setAdult] = useState(false)
  const [privacy, setPrivacy] = useState(false)
  const cleanName = name.split(/\s+/).filter(Boolean).join(' ')
  const finish = useMutation({
    mutationFn: async () => {
      await completeOnboarding(PRIVACY_NOTICE_VERSION)
      await updateMe(cleanName) // S-01: the name Tasks › Assigned to me matches against
    },
    onSuccess: () => navigate('/', { replace: true }),
  })
  const ready = adult && privacy && cleanName.length > 0
  return (
    <main className="mx-auto max-w-md space-y-4 p-6">
      <h1 className="text-title font-semibold">Welcome to MeetWise</h1>
      <p className="text-small text-text">{message('E-AUTH-09')}</p>
      <form
        className="space-y-3"
        onSubmit={(e) => {
          e.preventDefault()
          if (ready) finish.mutate()
        }}
      >
        <TextField
          label="Your name"
          autoComplete="name"
          maxLength={80}
          hint="The name people use for you in meetings. Tasks given to that name show under Tasks › Assigned to me."
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <Checkbox label="I am 18 or older" checked={adult} onChange={(e) => setAdult(e.target.checked)} />
        <Checkbox
          label={
            <>
              I have read the{' '}
              <Link to="/privacy" target="_blank" rel="noopener noreferrer" className="text-accent underline">
                Privacy Notice
              </Link>
            </>
          }
          checked={privacy}
          onChange={(e) => setPrivacy(e.target.checked)}
        />
        <Button type="submit" className="w-full" disabled={!ready || finish.isPending}>
          {finish.isPending ? 'Saving…' : 'Continue'}
        </Button>
      </form>
      {finish.error && <Alert kind="error">{(finish.error as Error).message}</Alert>}
    </main>
  )
}
