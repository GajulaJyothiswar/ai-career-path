import { describe, expect, it } from 'vitest'
import { canSubmitFeedback } from '../feedback'

describe('feedback consent', () => {
  it('requires an explicit affirmative consent', () => {
    expect(canSubmitFeedback(false)).toBe(false)
    expect(canSubmitFeedback(undefined)).toBe(false)
    expect(canSubmitFeedback('false')).toBe(false)
    expect(canSubmitFeedback(true)).toBe(true)
  })
})
