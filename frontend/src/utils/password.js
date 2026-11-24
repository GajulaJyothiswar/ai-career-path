export function passwordChecks(value = '') {
  return [
    { label: 'At least 8 characters', ok: value.length >= 8 },
    { label: 'Uppercase letter', ok: /[A-Z]/.test(value) },
    { label: 'Lowercase letter', ok: /[a-z]/.test(value) },
    { label: 'Number', ok: /\d/.test(value) },
    { label: 'Special character', ok: /[^A-Za-z0-9]/.test(value) },
  ]
}

export function passwordScore(value = '') {
  return passwordChecks(value).filter((check) => check.ok).length
}
