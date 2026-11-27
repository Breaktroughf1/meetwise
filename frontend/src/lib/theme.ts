/** Appearance preference: follow the system (default), or force light or dark. Stored per browser
 * (a viewer convenience); the CSS in styles/tokens.css does the rest. */
export type ThemePreference = 'system' | 'light' | 'dark'

export const THEME_KEY = 'meetwise.theme'

export function getThemePreference(): ThemePreference {
  try {
    const v = localStorage.getItem(THEME_KEY)
    return v === 'light' || v === 'dark' ? v : 'system'
  } catch {
    return 'system'
  }
}

export function applyTheme(pref: ThemePreference = getThemePreference()): void {
  const root = document.documentElement
  if (pref === 'system') delete root.dataset.theme
  else root.dataset.theme = pref
}

export function setThemePreference(pref: ThemePreference): void {
  try {
    if (pref === 'system') localStorage.removeItem(THEME_KEY)
    else localStorage.setItem(THEME_KEY, pref)
  } catch {
    /* storage unavailable: the choice lasts for this page only */
  }
  applyTheme(pref)
}
