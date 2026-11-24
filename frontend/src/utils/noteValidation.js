/** Shared guidance-note rules matching the counsellor API limits. */
export const NOTE_MAX_LENGTH = 3000

export function validateNote(value) {
  const trimmed = typeof value === 'string' ? value.trim() : ''
  if (!trimmed) return 'Enter a note before saving.'
  if (trimmed.length > NOTE_MAX_LENGTH) {
    return `Notes must be ${NOTE_MAX_LENGTH} characters or fewer.`
  }
  return ''
}
