import { message } from '../../lib/messages'

type AuthLikeError = { code?: string; status?: number; message?: string }

export function signInErrorMessage(error: AuthLikeError): string {
  if (error.status === 429 || error.code === 'over_request_rate_limit') return message('E-AUTH-03')
  if (error.code === 'email_not_confirmed') return message('E-AUTH-02')
  // Outage or network failure: don't tell the user their password is wrong.
  if (error.status === undefined || error.status === 0 || error.status >= 500)
    return message('E-GEN-01', { request_id: '-' })
  return message('E-AUTH-01')
}
