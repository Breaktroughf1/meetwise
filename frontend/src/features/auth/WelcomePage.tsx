import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { Alert, Button, Checkbox } from '../../components/ui'
import { completeOnboarding } from '../../lib/api'
import { message, PRIVACY_NOTICE_VERSION } from '../../lib/messages'

/** AUTH-06: first sign-in with Google. The same confirmations as the sign-up form (FSD S-01)
 * before a profile exists; until then the API answers E-AUTH-09. */
export function WelcomePage() {
  const navigate = useNavigate()
  const [adult, setAdult] = useState(false)
  const [privacy, setPrivacy] = useState(false)
  const finish = useMutation({
    mutationFn: () => completeOnboarding(PRIVACY_NOTICE_VERSION),
    onSuccess: () => navigate('/', { replace: true }),
  })
  return (
    <main className="mx-auto max-w-md space-y-4 p-6">
      <h1 className="text-2xl font-semibold">Welcome to MeetWise</h1>
      <p className="text-sm text-slate-700">{message('E-AUTH-09')}</p>
      <form
        className="space-y-3"
        onSubmit={(e) => {
          e.preventDefault()
          if (adult && privacy) finish.mutate()
        }}
      >
        <Checkbox label="I am 18 or older" checked={adult} onChange={(e) => setAdult(e.target.checked)} />
        <Checkbox
          label={
            <>
              I have read the{' '}
              <Link to="/privacy" target="_blank" rel="noopener noreferrer" className="text-indigo-700 underline">
                Privacy Notice
              </Link>
            </>
          }
          checked={privacy}
          onChange={(e) => setPrivacy(e.target.checked)}
        />
        <Button type="submit" className="w-full" disabled={!adult || !privacy || finish.isPending}>
          {finish.isPending ? 'Saving…' : 'Continue'}
        </Button>
      </form>
      {finish.error && <Alert kind="error">{(finish.error as Error).message}</Alert>}
    </main>
  )
}
