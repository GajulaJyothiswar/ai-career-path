import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { Check, Loader2, X } from 'lucide-react'
import AuthLayout from './AuthLayout'
import Button from '../../components/ui/Button'
import Alert from '../../components/ui/Alert'
import Field, { inputClass } from '../../components/ui/Field'
import { useAuth } from '../../context/AuthContext'
import { passwordChecks, passwordScore } from '../../utils/password'

export default function ResetPassword() {
  const location = useLocation()
  const navigate = useNavigate()
  const { resetPassword } = useAuth()
  const [token, setToken] = useState('')
  const [tokenNotice, setTokenNotice] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  // New flows pass the token through router state. Older links may still carry
  // ?token=, so read it once, remove it from the address bar and never echo it
  // back into a URL or document referrer.
  useEffect(() => {
    if (typeof window === 'undefined') return
    const params = new URLSearchParams(window.location.search)
    const legacyToken = params.get('token')
    const stateToken = typeof location.state?.token === 'string' ? location.state.token : ''
    if (stateToken) {
      setToken(stateToken)
    } else if (legacyToken) {
      setToken(legacyToken)
      setTokenNotice('The reset token was removed from the address bar. Keep it private.')
    }
    if (params.has('token')) {
      window.history.replaceState(null, '', window.location.pathname + window.location.hash)
    }
  }, [location.state])

  const submit = async (event) => {
    event.preventDefault()
    if (busy) return
    setError('')
    if (!token.trim()) {
      setError('Paste the reset token from your email to continue.')
      return
    }
    if (passwordScore(password) < 5) {
      setError('Please satisfy every password requirement.')
      return
    }
    if (password !== confirm) {
      setError('Passwords do not match.')
      return
    }
    setBusy(true)
    try {
      const data = await resetPassword(token.trim(), password, confirm)
      navigate('/login', { state: { message: data.message }, replace: true })
    } catch (err) {
      setError(err.normalizedMessage)
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthLayout
      title="Choose a new password"
      subtitle="Paste the reset token from your email, then use at least 8 characters with uppercase, lowercase, a number and a symbol."
      footer={<Button variant="ghost" to="/login" className="px-0 py-0">Back to login</Button>}
    >
      <form onSubmit={submit} className="space-y-4">
        {tokenNotice && <Alert type="info">{tokenNotice}</Alert>}
        {error && <Alert type="error">{error}</Alert>}

        <Field
          label="Reset token"
          htmlFor="reset-token"
          hint="The token is a one-time secret. Do not share it or include it in a URL."
        >
          <input
            id="reset-token"
            type="text"
            className={`${inputClass} font-mono text-xs`}
            value={token}
            onChange={(event) => {
              setToken(event.target.value)
              if (error) setError('')
            }}
            placeholder="Paste your reset token"
            autoComplete="off"
            spellCheck={false}
          />
        </Field>

        <Field label="New password" htmlFor="new-password">
          <input
            id="new-password"
            type="password"
            className={inputClass}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="new-password"
          />
        </Field>

        <ul className="grid grid-cols-1 gap-1.5 rounded-xl bg-slate-100/70 p-3 text-xs sm:grid-cols-2">
          {passwordChecks(password).map((check) => (
            <li key={check.label} className={`flex items-center gap-1.5 ${check.ok ? 'text-mint-700' : 'text-slate-500'}`}>
              {check.ok ? <Check size={13} /> : <X size={13} />} {check.label}
            </li>
          ))}
        </ul>

        <Field label="Confirm new password" htmlFor="confirm-password">
          <input
            id="confirm-password"
            type="password"
            className={inputClass}
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            autoComplete="new-password"
          />
        </Field>

        <Button type="submit" className="w-full py-3" disabled={busy}>
          {busy ? <><Loader2 size={17} className="animate-spin" /> Updating…</> : 'Set new password'}
        </Button>
      </form>
    </AuthLayout>
  )
}
