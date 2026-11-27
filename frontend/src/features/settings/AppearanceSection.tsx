import { useState } from 'react'
import { SegmentedControl } from '../../components/ui'
import { getThemePreference, setThemePreference, type ThemePreference } from '../../lib/theme'

/** Light or dark appearance, or follow the device. Remembered in this browser. */
export function AppearanceSection() {
  const [pref, setPref] = useState<ThemePreference>(getThemePreference)
  return (
    <section aria-labelledby="appearance-title" className="rounded-lg bg-surface p-5 shadow-1 sm:p-6">
      <h2 id="appearance-title" className="text-heading font-semibold">
        Appearance
      </h2>
      <p className="mt-1 text-small text-muted">Applies to this browser.</p>
      <SegmentedControl
        className="mt-4 max-w-sm"
        legend="Theme"
        hideLegend
        name="theme"
        value={pref}
        onChange={(v) => {
          setPref(v)
          setThemePreference(v)
        }}
        options={[
          { value: 'system', label: 'System' },
          { value: 'light', label: 'Light' },
          { value: 'dark', label: 'Dark' },
        ]}
      />
    </section>
  )
}
