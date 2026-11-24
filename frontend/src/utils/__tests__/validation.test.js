import { describe, expect, it } from 'vitest'
import { isPercentage, isValidEmail } from '../validation'
import { passwordChecks, passwordScore } from '../password'

describe('validation helpers', () => {
  it('accepts valid emails from any provider', () => {
    expect(isValidEmail('student@gmail.com')).toBe(true)
    expect(isValidEmail('student@outlook.com')).toBe(true)
    expect(isValidEmail('student@yahoo.co.in')).toBe(true)
    expect(isValidEmail('student@college.ac.in')).toBe(true)
    expect(isValidEmail('student@example.org')).toBe(true)
  })

  it('rejects malformed emails', () => {
    expect(isValidEmail('student@gmail')).toBe(false)
    expect(isValidEmail('student@@example.com')).toBe(false)
    expect(isValidEmail('')).toBe(false)
  })

  it('validates percentages', () => {
    expect(isPercentage('82.5')).toBe(true)
    expect(isPercentage('100')).toBe(true)
    expect(isPercentage('101')).toBe(false)
    expect(isPercentage('-1')).toBe(false)
  })
})

describe('password strength', () => {
  it('requires every rule for a full score', () => {
    expect(passwordScore('simple')).toBeLessThan(5)
    expect(passwordScore('StrongPass1!')).toBe(5)
    expect(passwordChecks('StrongPass1!').every((check) => check.ok)).toBe(true)
  })
})
