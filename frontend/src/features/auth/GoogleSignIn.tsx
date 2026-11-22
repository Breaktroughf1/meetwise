import { useState } from 'react'
import { Alert, Button } from '../../components/ui'
import { supabase } from '../../lib/supabase'

/** AUTH-06: shown only when the deployment enables Google sign-in (VITE_GOOGLE_AUTH=true). */
export const GOOGLE_ENABLED = import.meta.env.VITE_GOOGLE_AUTH === 'true'

export function GoogleSignIn() {
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  if (!GOOGLE_ENABLED) return null
  return (
    <div className="mt-4 space-y-2">
      <p className="text-center text-caption uppercase tracking-wide text-muted">or</p>
      <Button
        variant="secondary"
        className="w-full"
        disabled={busy}
        onClick={async () => {
          setBusy(true)
          setError(null)
          const { error: e } = await supabase.auth.signInWithOAuth({
            provider: 'google',
            options: { redirectTo: `${window.location.origin}/` },
          })
          if (e) {
            setError('Something went wrong. Reference: -.')
            setBusy(false)
          }
        }}
      >
        <span aria-hidden="true">G</span> Continue with Google
      </Button>
      {error && <Alert kind="error">{error}</Alert>}
    </div>
  )
}
