import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { Loader2 } from 'lucide-react'
import AuthLayout from './AuthLayout'
import Button from '../../components/ui/Button'
import Alert from '../../components/ui/Alert'
import Field, { inputClass } from '../../components/ui/Field'
import { useAuth } from '../../context/AuthContext'
import { isValidEmail } from '../../utils/validation'

export default function Login() {
  const navigate = useNavigate()
  const location = useLocation()
  const { login, user, error: authError, setError } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [remember, setRemember] = useState(false)
  const [localError, setLocalError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (user) navigate(user.dashboard || '/', { replace: true })
  }, [user, navigate])

  const submit = async (event) => {
    event.preventDefault()
    setLocalError('')
    setError(null)
    if (!isValidEmail(email)) {
      setLocalError('Enter a valid email address.')
      return
    }
    if (!password) {
      setLocalError('Enter your password.')
      return
    }
    setBusy(true)
    try {
      const account = await login(email, password, remember)
      navigate(location.state?.from || account.dashboard || '/', { replace: true })
    } catch {
      // AuthContext holds the error message.
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthLayout
      title="Welcome back"
      subtitle="Log in to continue your career exploration."
      footer={
        <>
          New here? <Button variant="ghost" to="/register" className="px-0 py-0">Create an account</Button>
        </>
      }
    >
      <form onSubmit={submit} className="space-y-4" noValidate>
        {location.state?.message && <Alert type="success">{location.state.message}</Alert>}
        {(localError || authError) && <Alert type="error">{localError || authError}</Alert>}

        <Field label="Email address" htmlFor="login-email">
          <input
            id="login-email"
            type="email"
            className={inputClass}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            autoComplete="email"
          />
        </Field>

        <Field label="Password" htmlFor="login-password">
          <input
            id="login-password"
            type="password"
            className={inputClass}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Your password"
            autoComplete="current-password"
          />
        </Field>

        <div className="flex items-center justify-between text-sm">
          <label className="flex items-center gap-2 text-slate-600">
            <input
              type="checkbox"
              className="h-4 w-4 rounded border-slate-300 text-ink-600 focus:ring-ink-500"
              checked={remember}
              onChange={(e) => setRemember(e.target.checked)}
            />
            Remember me
          </label>
          <Link to="/forgot-password" className="font-semibold text-ink-600 hover:underline">Forgot password?</Link>
        </div>

        <Button type="submit" className="w-full py-3" disabled={busy}>
          {busy ? <><Loader2 size={17} className="animate-spin" /> Logging in…</> : 'Log in'}
        </Button>

        <p className="text-center text-xs leading-relaxed text-slate-400">
          Admin and counsellor accounts are issued by the platform administrator.
        </p>
      </form>
    </AuthLayout>
  )
}
