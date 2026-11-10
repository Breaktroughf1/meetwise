// Where the Supabase session (access + refresh token) is kept in the browser (RR-7).
// Default: sessionStorage, so closing the tab ends the session and other tabs cannot read it.
// "Keep me signed in" opts in to localStorage for this device. Reads check both stores so a
// session written before this change keeps working; the next write moves it to the right store.

export const KEEP_SIGNED_IN_KEY = 'meetwise.keepSignedIn'

function safe<T>(fn: () => T, fallback: T): T {
  try {
    return fn()
  } catch {
    return fallback // storage blocked (private mode, disabled cookies)
  }
}

export function keepSignedIn(): boolean {
  return safe(() => localStorage.getItem(KEEP_SIGNED_IN_KEY) === '1', false)
}

export function setKeepSignedIn(keep: boolean): void {
  safe(() => (keep ? localStorage.setItem(KEEP_SIGNED_IN_KEY, '1') : localStorage.removeItem(KEEP_SIGNED_IN_KEY)), undefined)
}

export const authStorage = {
  getItem(key: string): string | null {
    return safe(() => sessionStorage.getItem(key) ?? localStorage.getItem(key), null)
  },
  setItem(key: string, value: string): void {
    const [target, other] = keepSignedIn() ? [localStorage, sessionStorage] : [sessionStorage, localStorage]
    safe(() => {
      target.setItem(key, value)
      other.removeItem(key)
    }, undefined)
  },
  removeItem(key: string): void {
    safe(() => {
      sessionStorage.removeItem(key)
      localStorage.removeItem(key)
    }, undefined)
  },
}
