import { beforeEach, describe, expect, it, vi } from 'vitest'

const { mockApi, requestHandlers, responseHandlers } = vi.hoisted(() => {
  const requestHandlers = []
  const responseHandlers = []
  const mockApi = {
    interceptors: {
      request: { use: (handler) => requestHandlers.push(handler) },
      response: { use: (_onFulfilled, onRejected) => responseHandlers.push(onRejected) },
    },
    get: vi.fn(),
    request: vi.fn(),
  }
  return { mockApi, requestHandlers, responseHandlers }
})

vi.mock('axios', () => ({
  default: { create: () => mockApi },
}))

import { clearCsrfToken } from '../client'

describe('CSRF-aware API client', () => {
  beforeEach(() => {
    clearCsrfToken()
    mockApi.get.mockReset()
    mockApi.request.mockReset()
  })

  it('fetches and attaches a CSRF header to mutations', async () => {
    mockApi.get.mockResolvedValueOnce({ data: { csrfToken: 'token-123' } })
    const requestInterceptor = requestHandlers.at(-1)
    const config = { method: 'post', url: '/student/profile', headers: {} }

    await requestInterceptor(config)

    expect(mockApi.get).toHaveBeenCalledWith('/auth/csrf')
    expect(config.headers['X-CSRF-Token']).toBe('token-123')
  })

  it('reuses the cached CSRF token for later mutations', async () => {
    mockApi.get.mockResolvedValueOnce({ data: { csrfToken: 'token-123' } })
    const requestInterceptor = requestHandlers.at(-1)
    const first = { method: 'post', url: '/student/profile', headers: {} }
    const second = { method: 'patch', url: '/student/profile', headers: {} }

    await requestInterceptor(first)
    await requestInterceptor(second)

    expect(mockApi.get).toHaveBeenCalledTimes(1)
    expect(first.headers['X-CSRF-Token']).toBe('token-123')
    expect(second.headers['X-CSRF-Token']).toBe('token-123')
  })

  it('does not fetch a token for safe requests', async () => {
    const requestInterceptor = requestHandlers.at(-1)
    const config = { method: 'get', url: '/auth/me', headers: {} }

    await requestInterceptor(config)

    expect(mockApi.get).not.toHaveBeenCalled()
    expect(config.headers['X-CSRF-Token']).toBeUndefined()
  })

  it('recovers once from csrf_failed by refreshing the token', async () => {
    mockApi.get.mockResolvedValue({ data: { csrfToken: 'fresh-token' } })
    mockApi.request.mockResolvedValue({ data: { ok: true } })
    const responseInterceptor = responseHandlers.at(-1)
    const config = {
      method: 'patch',
      url: '/student/profile',
      headers: { 'X-CSRF-Token': 'stale-token' },
    }
    const error = {
      config,
      response: { data: { error: { code: 'csrf_failed', message: 'CSRF failed' } } },
    }

    const result = await responseInterceptor(error)

    expect(result).toEqual({ data: { ok: true } })
    expect(config.headers['X-CSRF-Token']).toBe('fresh-token')
    expect(mockApi.request).toHaveBeenCalledTimes(1)
  })

  it('does not replay public auth requests on csrf_failed', async () => {
    const responseInterceptor = responseHandlers.at(-1)
    const error = {
      config: { method: 'post', url: '/auth/login', headers: {} },
      response: { data: { error: { code: 'csrf_failed', message: 'CSRF failed' } } },
    }

    await expect(responseInterceptor(error)).rejects.toMatchObject({
      normalizedMessage: 'CSRF failed',
    })
    expect(mockApi.request).not.toHaveBeenCalled()
  })

  it('refreshes the token for invitation mutations on csrf_failed', async () => {
    mockApi.get.mockResolvedValue({ data: { csrfToken: 'fresh-token' } })
    mockApi.request.mockResolvedValue({ data: { ok: true } })
    const responseInterceptor = responseHandlers.at(-1)
    const config = {
      method: 'post',
      url: '/invitations/PF-S-ABC123/accept',
      headers: { 'X-CSRF-Token': 'stale-token' },
    }
    const error = {
      config,
      response: { data: { error: { code: 'csrf_failed', message: 'CSRF failed' } } },
    }

    const result = await responseInterceptor(error)

    expect(result).toEqual({ data: { ok: true } })
    expect(config.headers['X-CSRF-Token']).toBe('fresh-token')
    expect(mockApi.request).toHaveBeenCalledTimes(1)
  })

  it('clears the token and notifies the app when a session is invalidated', async () => {
    const listener = vi.fn()
    window.addEventListener('auth:session-invalidated', listener)
    const responseInterceptor = responseHandlers.at(-1)
    const error = {
      config: { method: 'get', url: '/auth/me', headers: {} },
      response: {
        data: { error: { code: 'session_invalidated', message: 'Session invalidated' } },
      },
    }

    await expect(responseInterceptor(error)).rejects.toBe(error)

    expect(listener).toHaveBeenCalledTimes(1)
    window.removeEventListener('auth:session-invalidated', listener)
  })
})
