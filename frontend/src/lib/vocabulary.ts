// STT-05 names and terms (FSD S-04): same rules as the server (backend/app/services/stt_hints.py).
export const MAX_TERMS = 50
const MAX_TERM_CHARS = 50
const MAX_TERM_WORDS = 6

/** One entry per line or separated by commas; blanks and case-insensitive repeats removed. */
export function parseTerms(text: string): string[] {
  const seen = new Set<string>()
  const terms: string[] = []
  for (const raw of text.split(/[\n,]/)) {
    const term = raw.split(/\s+/).filter(Boolean).join(' ')
    if (!term || seen.has(term.toLowerCase())) continue
    seen.add(term.toLowerCase())
    terms.push(term)
  }
  return terms
}

export function termsAreValid(terms: string[]): boolean {
  return (
    terms.length <= MAX_TERMS &&
    terms.every(
      (t) => t.length <= MAX_TERM_CHARS && t.split(' ').length <= MAX_TERM_WORDS && /\p{L}/u.test(t),
    )
  )
}
