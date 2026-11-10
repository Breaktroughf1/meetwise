import type { Session } from '@supabase/supabase-js'

/** The access token's assurance level ('aal1' = password only, 'aal2' = second factor done). */
export function tokenAal(accessToken: string): string {
  try {
    const part = accessToken.split('.')[1] ?? ''
    const json = atob(part.replace(/-/g, '+').replace(/_/g, '/'))
    const claims = JSON.parse(json) as { aal?: unknown }
    return typeof claims.aal === 'string' ? claims.aal : 'aal1'
  } catch {
    return 'aal1'
  }
}

/** RR-5: the user has turned on two-step verification but this session has not passed it yet.
 * The API enforces the same rule (E-AUTH-05); this only decides where the UI sends the user. */
export function needsSecondFactor(session: Session | null): boolean {
  if (!session) return false
  const verified = (session.user.factors ?? []).some((f) => f.status === 'verified')
  return verified && tokenAal(session.access_token) !== 'aal2'
}

type AuthLikeError = { code?: string; reasons?: unknown }

/** GoTrue rejects passwords found in known breaches (Have I Been Pwned) with weak_password/pwned. */
export function isBreachedPassword(error: AuthLikeError | null | undefined): boolean {
  return (
    error?.code === 'weak_password' && Array.isArray(error.reasons) && error.reasons.includes('pwned')
  )
}
