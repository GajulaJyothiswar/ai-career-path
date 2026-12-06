import axios from 'axios'
const api = axios.create({
  baseURL: `${import.meta.env.VITE_API_BASE_URL || ''}/api`,
  withCredentials: true,
  headers: { 'Content-Type': 'application/json' },
})

const CSRF_HEADER = 'X-CSRF-Token'
const SAFE_METHODS = new Set(['get', 'head', 'options', 'trace'])

// These auth calls are exempt from CSRF on the server because they cannot
// depend on an existing login session; rate limiting and validation protect
// them instead. Invitation mutations are deliberately not listed: an existing
// user may be logged in, so a stale CSRF token must still be refreshable.
const PUBLIC_MUTATIONS = new Set([
  '/auth/csrf',
  '/auth/register',
  '/auth/verify-email',
  '/auth/resend-otp',
  '/auth/login',
  '/auth/forgot-password',
  '/auth/verify-reset-token',
  '/auth/reset-password',
])

let csrfToken = null
let csrfRequest = null

function requestPath(config) {
  const url = config?.url || ''
  return url.split('?')[0].replace(/^\/api/, '')
}

function isPublicMutation(path) {
  return PUBLIC_MUTATIONS.has(path)
}

function getHeader(headers, name) {
  if (!headers) return undefined
  return typeof headers.get === 'function' ? headers.get(name) : headers[name]
}

function setHeader(config, name, value) {
  if (!config.headers) config.headers = {}
  if (typeof config.headers.set === 'function') config.headers.set(name, value)
  else config.headers[name] = value
}

function fetchCsrfToken() {
  if (csrfRequest) return csrfRequest
  csrfRequest = api
    .get('/auth/csrf')
    .then((response) => {
      const token = response.data?.csrfToken
      if (!token) throw new Error('CSRF token was not returned by the server.')
      csrfToken = token
      return token
    })
    .finally(() => {
      csrfRequest = null
    })
  return csrfRequest
}

/** Discard the cached token after logout or a reset that clears the session. */
export function clearCsrfToken() {
  csrfToken = null
  csrfRequest = null
}

/** Fetch and cache the token for the current session. */
export function ensureCsrfToken() {
  return csrfToken ? Promise.resolve(csrfToken) : fetchCsrfToken()
}

api.interceptors.request.use(async (config) => {
  const method = (config.method || 'get').toLowerCase()
  if (SAFE_METHODS.has(method) || getHeader(config.headers, CSRF_HEADER)) return config

  const token = await ensureCsrfToken()
  setHeader(config, CSRF_HEADER, token)
  return config
})

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const config = error.config
    const code = error.response?.data?.error?.code
    const method = (config?.method || 'get').toLowerCase()

    if (
      code === 'csrf_failed' &&
      config &&
      !SAFE_METHODS.has(method) &&
      !config._csrfRetried &&
      !isPublicMutation(requestPath(config))
    ) {
      config._csrfRetried = true
      clearCsrfToken()
      try {
        const token = await fetchCsrfToken()
        setHeader(config, CSRF_HEADER, token)
        return await api.request(config)
      } catch (refreshError) {
        error.normalizedMessage =
          refreshError.normalizedMessage || 'Your session expired. Please refresh and try again.'
        return Promise.reject(error)
      }
    }

    if (code === 'session_invalidated') {
      clearCsrfToken()
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('auth:session-invalidated'))
      }
    }

    const message =
      error.response?.data?.error?.message ||
      error.message ||
      'Something went wrong. Please try again.'
    error.normalizedMessage = message
    return Promise.reject(error)
  },
)

export const getHealth = () => api.get('/health')

export default api
