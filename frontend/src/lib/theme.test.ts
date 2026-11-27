import { beforeEach, expect, test } from 'vitest'
import { applyTheme, getThemePreference, setThemePreference, THEME_KEY } from './theme'

beforeEach(() => {
  localStorage.clear()
  delete document.documentElement.dataset.theme
})

test('follows the system by default and applies a stored choice', () => {
  expect(getThemePreference()).toBe('system')
  applyTheme()
  expect(document.documentElement.dataset.theme).toBeUndefined()
  setThemePreference('dark')
  expect(localStorage.getItem(THEME_KEY)).toBe('dark')
  expect(document.documentElement.dataset.theme).toBe('dark')
  setThemePreference('system')
  expect(localStorage.getItem(THEME_KEY)).toBeNull()
  expect(document.documentElement.dataset.theme).toBeUndefined()
})

test('ignores unknown stored values', () => {
  localStorage.setItem(THEME_KEY, 'neon')
  expect(getThemePreference()).toBe('system')
})
