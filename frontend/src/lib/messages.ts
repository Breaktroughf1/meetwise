// User-facing messages from docs/07-fsd.md §5. Keep in sync with backend app/core/errors.py.
export const MESSAGES = {
  'E-AUTH-01': 'Email or password is incorrect.',
  'E-AUTH-02': 'Please verify your email first.',
  'E-AUTH-03': 'Too many attempts. Try again in a few minutes.',
  'E-AUTH-04': 'Your session has expired. Please sign in again.',
  'E-GEN-01': 'Something went wrong. Reference: {request_id}.',
  'E-GEN-02': "We couldn't find that.",
  'E-GEN-03': 'Some details are missing or invalid. Check them and try again.',
  'E-GEN-04': "This can't be done right now.",
} as const

export type MessageCode = keyof typeof MESSAGES

export function message(code: MessageCode, params: Record<string, string> = {}): string {
  return MESSAGES[code].replace(/\{(\w+)\}/g, (_, k: string) => params[k] ?? '-')
}

export const SIGNUP_SUCCESS = 'Check your inbox to verify your email.'
export const PRIVACY_NOTICE_VERSION = 'v0.1'
