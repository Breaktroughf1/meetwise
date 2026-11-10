import type { Session } from '@supabase/supabase-js'
import { describe, expect, test } from 'vitest'
import { jwtWith } from '../../test/fixtures'
import { isBreachedPassword, needsSecondFactor, tokenAal } from './mfa'


const session = (aal: string, factors: { status: string }[]) =>
  ({ access_token: jwtWith({ aal }), user: { id: 'u1', factors } }) as unknown as Session

describe('two-step verification state (RR-5)', () => {
  test('reads the aal claim; unreadable tokens count as aal1', () => {
    expect(tokenAal(jwtWith({ aal: 'aal2' }))).toBe('aal2')
    expect(tokenAal('not-a-jwt')).toBe('aal1')
  })

  test('only a verified factor with an aal1 token needs the second step', () => {
    expect(needsSecondFactor(null)).toBe(false)
    expect(needsSecondFactor(session('aal1', []))).toBe(false)
    expect(needsSecondFactor(session('aal1', [{ status: 'unverified' }]))).toBe(false)
    expect(needsSecondFactor(session('aal1', [{ status: 'verified' }]))).toBe(true)
    expect(needsSecondFactor(session('aal2', [{ status: 'verified' }]))).toBe(false)
  })

  test('recognises GoTrue breached-password errors only', () => {
    expect(isBreachedPassword({ code: 'weak_password', reasons: ['pwned'] })).toBe(true)
    expect(isBreachedPassword({ code: 'weak_password', reasons: ['length'] })).toBe(false)
    expect(isBreachedPassword({ code: 'invalid_credentials' })).toBe(false)
    expect(isBreachedPassword(null)).toBe(false)
  })
})
