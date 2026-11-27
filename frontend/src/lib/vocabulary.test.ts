import { expect, test } from 'vitest'
import { MAX_TERMS, parseTerms, termsAreValid } from './vocabulary'

test('splits on commas and new lines, trims, removes blanks and repeats', () => {
  expect(parseTerms('Supabase, FastAPI\n  Anita   Menon \n\nsupabase,')).toEqual(['Supabase', 'FastAPI', 'Anita Menon'])
  expect(parseTerms('')).toEqual([])
})

test('validates count, length, word count and letters like the server', () => {
  expect(termsAreValid(['Supabase', 'Q4 plan'])).toBe(true)
  expect(termsAreValid(Array.from({ length: MAX_TERMS + 1 }, (_, i) => `term${i}`))).toBe(false)
  expect(termsAreValid(['x'.repeat(51)])).toBe(false)
  expect(termsAreValid(['one two three four five six seven'])).toBe(false)
  expect(termsAreValid(['2026'])).toBe(false)
})
