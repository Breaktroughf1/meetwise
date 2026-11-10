import { useEffect } from 'react'
import { keepSignedIn } from '../../lib/authStorage'

export const IDLE_TIMEOUT_MS = 30 * 60_000
export const IDLE_SIGNED_OUT_KEY = 'meetwise.idleSignedOut'
const ACTIVITY_EVENTS = ['pointerdown', 'keydown', 'wheel', 'touchstart', 'scroll'] as const

/** Signs a tab session out after IDLE_TIMEOUT_MS without user activity (RR-7, E-AUTH-07).
 * Compares timestamps on a short interval, so it also fires after the computer wakes from sleep.
 * Sessions the user chose to keep ("Keep me signed in") rely on the server-side inactivity limit. */
export function useIdleSignOut(active: boolean, onIdle: () => void, timeoutMs = IDLE_TIMEOUT_MS): void {
  useEffect(() => {
    if (!active || keepSignedIn()) return
    let last = Date.now()
    let fired = false
    const touch = () => {
      last = Date.now()
    }
    for (const name of ACTIVITY_EVENTS) window.addEventListener(name, touch, { passive: true })
    const timer = window.setInterval(() => {
      if (!fired && Date.now() - last >= timeoutMs) {
        fired = true
        onIdle()
      }
    }, Math.min(15_000, timeoutMs))
    return () => {
      window.clearInterval(timer)
      for (const name of ACTIVITY_EVENTS) window.removeEventListener(name, touch)
    }
  }, [active, onIdle, timeoutMs])
}
