// Design-system guard: every colour, size and icon in the app comes from src/styles/tokens.css and
// the shared primitives. This fails on hard-coded values so they can't creep back in.
/// <reference types="node" />
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { expect, test } from 'vitest'

const SRC = dirname(fileURLToPath(import.meta.url))
function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name)
    if (statSync(path).isDirectory()) return name === 'test' ? [] : files(path)
    return /\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name) ? [path] : []
  })
}

const RULES: [string, RegExp][] = [
  [
    'raw Tailwind palette class (use a token: bg-surface, text-muted, bg-accent …)',
    /\b(?:bg|text|border|ring|divide|outline|accent|fill|stroke|from|to|via|decoration|shadow)-(?:white|black|slate|gray|zinc|neutral|stone|indigo|red|emerald|amber|green|blue|yellow|orange|rose|sky|violet|purple|pink|teal|cyan|lime|fuchsia)(?:-\d{2,3})?\b/,
  ],
  ['hex colour (use a token)', /#[0-9a-fA-F]{6}\b/],
  ['arbitrary pixel value (use the spacing/type scale)', /\[\d+(?:\.\d+)?px\]/],
  ['default Tailwind text size (use text-caption/small/body/heading/title/display)', /\btext-(?:xs|sm|base|lg|xl|[2-9]xl)\b/],
  ['emoji or symbol used as an icon (use <Icon as={…}> with Lucide)', /aria-hidden="true">\s*[←-⯿☀-➿]|[\u{1F300}-\u{1FAFF}]/u],
]

test('screens use tokens and primitives only', () => {
  const problems: string[] = []
  for (const file of files(SRC)) {
    if (file.includes(`${join('styles', '')}`)) continue
    readFileSync(file, 'utf8')
      .split('\n')
      .forEach((line, i) => {
        for (const [why, re] of RULES) if (re.test(line)) problems.push(`${file.replace(SRC, 'src')}:${i + 1} ${why}`)
      })
  }
  expect(problems).toEqual([])
})
