import { renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest'
import { setKeepSignedIn } from '../../lib/authStorage'
import { useIdleSignOut } from './useIdleSignOut'

const TIMEOUT = 60_000

beforeEach(() => {
  vi.useFakeTimers()
  localStorage.clear()
})
afterEach(() => vi.useRealTimers())

describe('useIdleSignOut (RR-7, E-AUTH-07)', () => {
  test('signs out once after the timeout without activity', () => {
    const onIdle = vi.fn()
    renderHook(() => useIdleSignOut(true, onIdle, TIMEOUT))
    vi.advanceTimersByTime(TIMEOUT - 1_000)
    expect(onIdle).not.toHaveBeenCalled()
    vi.advanceTimersByTime(TIMEOUT)
    expect(onIdle).toHaveBeenCalledTimes(1)
  })

  test('activity resets the clock', () => {
    const onIdle = vi.fn()
    renderHook(() => useIdleSignOut(true, onIdle, TIMEOUT))
    vi.advanceTimersByTime(TIMEOUT - 5_000)
    window.dispatchEvent(new Event('keydown'))
    vi.advanceTimersByTime(TIMEOUT - 5_000)
    expect(onIdle).not.toHaveBeenCalled()
    vi.advanceTimersByTime(10_000)
    expect(onIdle).toHaveBeenCalledTimes(1)
  })

  test('does nothing when signed out or when the user chose to stay signed in', () => {
    const onIdle = vi.fn()
    renderHook(() => useIdleSignOut(false, onIdle, TIMEOUT))
    setKeepSignedIn(true)
    renderHook(() => useIdleSignOut(true, onIdle, TIMEOUT))
    vi.advanceTimersByTime(TIMEOUT * 3)
    expect(onIdle).not.toHaveBeenCalled()
  })
})
