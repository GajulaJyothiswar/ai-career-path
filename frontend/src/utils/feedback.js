/** Feedback is stored only after an explicit, affirmative consent choice. */
export function canSubmitFeedback(consent) {
  return consent === true
}
