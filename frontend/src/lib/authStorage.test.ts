import { beforeEach, describe, expect, test } from 'vitest'
import { authStorage, KEEP_SIGNED_IN_KEY, keepSignedIn, setKeepSignedIn } from './authStorage'

const KEY = 'sb-localhost-auth-token'

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
})

describe('authStorage (RR-7)', () => {
  test('by default the session lives in sessionStorage only (ends with the tab)', () => {
    expect(keepSignedIn()).toBe(false)
    authStorage.setItem(KEY, 'token')
    expect(sessionStorage.getItem(KEY)).toBe('token')
    expect(localStorage.getItem(KEY)).toBeNull()
    expect(authStorage.getItem(KEY)).toBe('token')
  })

  test('"Keep me signed in" stores it in localStorage and removes the tab copy', () => {
    sessionStorage.setItem(KEY, 'old')
    setKeepSignedIn(true)
    expect(localStorage.getItem(KEEP_SIGNED_IN_KEY)).toBe('1')
    authStorage.setItem(KEY, 'new')
    expect(localStorage.getItem(KEY)).toBe('new')
    expect(sessionStorage.getItem(KEY)).toBeNull()
  })

  test('turning it off moves an existing session out of localStorage on the next write', () => {
    localStorage.setItem(KEY, 'persisted') // e.g. written before this change
    expect(authStorage.getItem(KEY)).toBe('persisted')
    setKeepSignedIn(false)
    authStorage.setItem(KEY, 'refreshed')
    expect(localStorage.getItem(KEY)).toBeNull()
    expect(sessionStorage.getItem(KEY)).toBe('refreshed')
  })

  test('sign-out removes the session from both stores', () => {
    localStorage.setItem(KEY, 'a')
    sessionStorage.setItem(KEY, 'b')
    authStorage.removeItem(KEY)
    expect(authStorage.getItem(KEY)).toBeNull()
  })
})
