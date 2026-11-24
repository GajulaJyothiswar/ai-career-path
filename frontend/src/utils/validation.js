const EMAIL_RE = /^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/

export const isValidEmail = (value = '') => EMAIL_RE.test(value.trim())

export const isPercentage = (value) => {
  const number = Number(value)
  return value !== '' && Number.isFinite(number) && number >= 0 && number <= 100
}
