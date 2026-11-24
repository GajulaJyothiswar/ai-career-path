import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import api, { clearCsrfToken, ensureCsrfToken } from '../api/client'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const refresh = useCallback(async () => {
    try {
      const { data } = await api.get('/auth/me')
      setUser(data.user)
    } catch {
      setUser(null)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    refresh()
  }, [refresh])

  useEffect(() => {
    const handleSessionInvalidated = () => refresh()
    window.addEventListener('auth:session-invalidated', handleSessionInvalidated)
    return () => window.removeEventListener('auth:session-invalidated', handleSessionInvalidated)
  }, [refresh])

  const login = async (email, password, remember = false) => {
    setError(null)
    try {
      const { data } = await api.post('/auth/login', { email, password, remember })
      setUser(data.user)
      // The server rotates the CSRF token at login. Drop any pre-login value
      // before warming the new token so the first mutation uses the right one.
      clearCsrfToken()
      try {
        await ensureCsrfToken()
      } catch {
        // The request interceptor will fetch it on demand instead.
      }
      return data.user
    } catch (err) {
      setError(err.normalizedMessage)
      throw err
    }
  }

  const register = async (payload) => {
    setError(null)
    try {
      const { data } = await api.post('/auth/register', payload)
      return data
    } catch (err) {
      setError(err.normalizedMessage)
      throw err
    }
  }

  const verifyEmail = async (email, otp) => {
    const { data } = await api.post('/auth/verify-email', { email, otp })
    return data
  }

  const resendOtp = async (email) => {
    const { data } = await api.post('/auth/resend-otp', { email })
    return data
  }

  const requestPasswordReset = async (email) => {
    const { data } = await api.post('/auth/forgot-password', { email })
    return data
  }

  const resetPassword = async (token, newPassword, confirmPassword) => {
    const { data } = await api.post('/auth/reset-password', {
      token,
      new_password: newPassword,
      confirm_password: confirmPassword,
    })
    clearCsrfToken()
    return data
  }

  const logout = async () => {
    try {
      // Account deletion already clears the server-side session, so a 401 from
      // this best-effort call must not block the post-deletion redirect.
      await api.post('/auth/logout').catch(() => {})
    } finally {
      clearCsrfToken()
      setUser(null)
    }
  }

  const value = useMemo(
    () => ({
      user,
      loading,
      error,
      setError,
      login,
      register,
      verifyEmail,
      resendOtp,
      requestPasswordReset,
      resetPassword,
      logout,
      refresh,
    }),
    [user, loading, error, refresh],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside an AuthProvider')
  return context
}
