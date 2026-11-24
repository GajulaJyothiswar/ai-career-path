import { describe, expect, it } from 'vitest'
import { NOTE_MAX_LENGTH, validateNote } from '../noteValidation'

describe('guidance note validation', () => {
  it('rejects empty and whitespace-only notes', () => {
    expect(validateNote('')).toBe('Enter a note before saving.')
    expect(validateNote('   \n  ')).toBe('Enter a note before saving.')
    expect(validateNote(null)).toBe('Enter a note before saving.')
  })

  it('rejects notes longer than the API limit', () => {
    expect(validateNote('a'.repeat(NOTE_MAX_LENGTH + 1))).toContain('3000')
  })

  it('accepts a trimmed note within the limit', () => {
    expect(validateNote('  Review the Python roadmap.  ')).toBe('')
    expect(validateNote('a'.repeat(NOTE_MAX_LENGTH))).toBe('')
  })
})
