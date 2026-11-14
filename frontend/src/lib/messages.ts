// User-facing messages from docs/07-fsd.md §5. Keep in sync with backend app/core/errors.py.
export const MESSAGES = {
  'E-AUTH-01': 'Email or password is incorrect.',
  'E-AUTH-02': 'Please verify your email first.',
  'E-AUTH-03': 'Too many attempts. Try again in a few minutes.',
  'E-AUTH-04': 'Your session has expired. Please sign in again.',
  'E-AUTH-05': 'Enter the code from your authenticator app to continue.',
  'E-AUTH-09': 'Confirm your age and accept the Privacy Notice to finish setting up your account.',
  'E-AUTH-06': 'This password has appeared in a data breach. Choose a different one.',
  'E-AUTH-08': "That code didn't work. Check your authenticator app and try again.",
  'E-AUTH-07': 'You were signed out after 30 minutes without activity.',
  'E-UPL-01':
    "This file type isn't supported. Use MP3, WAV or M4A audio, or a TXT, DOCX, VTT or SRT transcript.",
  'E-UPL-02': 'This file is larger than {limit} MB.',
  'E-UPL-03': 'Recordings can be up to {limit} minutes.',
  'E-UPL-04': "We couldn't read this file. It may be damaged.",
  'E-UPL-06': 'This file was blocked by our malware scan.',
  'E-GEN-01': 'Something went wrong. Reference: {request_id}.',
  'E-GEN-02': "We couldn't find that.",
  'E-GEN-03': 'Some details are missing or invalid. Check them and try again.',
  'E-GEN-04': "This can't be done right now.",
  'E-GEN-05': 'Too many requests. Try again in a few minutes.',
} as const

export type MessageCode = keyof typeof MESSAGES

export function message(code: MessageCode, params: Record<string, string> = {}): string {
  return MESSAGES[code].replace(/\{(\w+)\}/g, (_, k: string) => params[k] ?? '-')
}

export const SIGNUP_SUCCESS = 'Check your inbox to verify your email.'
export const PRIVACY_NOTICE_VERSION = 'v0.1'

// Demo limits (docs/demo/00-mvp-demo-plan.md §2); the server re-checks everything (BR-01..04).
export const LIMITS = { audioMb: 50, audioMin: 60, transcriptMb: 2, transcriptChars: 120_000 }

export const PROVIDER_NOTICE =
  'Audio is transcribed by AssemblyAI and analysed by Google Gemini (paid API; your content is not used to train their models).'

// AI-03: shown instead when Gemini runs on its free tier (GEMINI_TIER=free; MVP/college use only).
export const PROVIDER_NOTICE_FREE =
  'Audio is transcribed by AssemblyAI and analysed by Google Gemini on its free tier: Google may use this content to improve its products. Use sample recordings, or recordings everyone has agreed to share.'

// STT-05 names and terms field (FSD S-04).
export const TERMS_HELP = 'Helps the transcript spell names and jargon correctly.'
export const TERMS_INVALID = 'Use up to 50 names or terms, each up to 50 characters and 6 words.'

export const CONSENT_LABEL =
  'Everyone in this recording knows it is being processed by MeetWise and its AI providers'

export const ACCOUNT_DELETED = 'Your account and all its meetings, notes and files have been deleted.'
export const ACCOUNT_DELETED_KEY = 'meetwise.accountDeleted'
export const RESET_SENT =
  "If an account exists for that email, we've sent a link to reset your password. It expires in 1 hour."
export const RESET_LINK_INVALID = 'This reset link is invalid or has expired. Request a new one.'
export const PASSWORD_CHANGED = 'Your password has been changed. Sign in with your new password.'
export const PASSWORD_CHANGED_KEY = 'meetwise.passwordChanged'
export const DEMO_MODE =
  'Demo mode: transcription and notes are simulated with sample data. Add AssemblyAI and Gemini keys in backend/.env for real results.'
