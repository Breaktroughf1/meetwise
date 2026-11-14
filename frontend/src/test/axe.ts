import axe from 'axe-core'
import { expect } from 'vitest'

/** Runs axe-core (WCAG 2.1 A/AA rules) on the rendered DOM. Colour contrast needs a real layout
 * engine, so it is checked in the browser (e2e/a11y.cjs), not here in jsdom. */
export async function expectNoAxeViolations(root: Element = document.body) {
  const result = await axe.run(root, {
    runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'best-practice'] },
    rules: { 'color-contrast': { enabled: false } },
  })
  const summary = result.violations.map(
    (v) => `${v.id} (${v.impact}): ${v.help} — ${v.nodes.map((n) => n.target.join(' ')).slice(0, 3).join(', ')}`,
  )
  expect(summary).toEqual([])
}
