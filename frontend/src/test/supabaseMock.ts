import { vi } from 'vitest'

// Shared mock for src/lib/supabase used by component tests.
export const authMock = {
  getSession: vi.fn(),
  onAuthStateChange: vi.fn(() => ({ data: { subscription: { unsubscribe: vi.fn() } } })),
  signUp: vi.fn(),
  signInWithPassword: vi.fn(),
  signOut: vi.fn(),
  resend: vi.fn(),
  refreshSession: vi.fn(),
  resetPasswordForEmail: vi.fn(),
  updateUser: vi.fn(),
  mfa: {
    listFactors: vi.fn(),
    enroll: vi.fn(),
    challengeAndVerify: vi.fn(),
    unenroll: vi.fn(),
  },
}

export function setSession(session: unknown) {
  authMock.getSession.mockResolvedValue({ data: { session } })
}

export const fakeSession = {
  access_token: 'token',
  user: { id: 'u1', email: 'priya@example.test' },
}
