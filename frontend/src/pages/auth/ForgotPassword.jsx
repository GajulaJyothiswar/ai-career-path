import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Loader2 } from 'lucide-react'
import AuthLayout from './AuthLayout'
import Button from '../../components/ui/Button'
import Alert from '../../components/ui/Alert'
import Field, { inputClass } from '../../components/ui/Field'
import { useAuth } from '../../context/AuthContext'
import { isValidEmail } from '../../utils/validation'

export default function ForgotPassword() {
  const { requestPasswordReset } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [message, setMessage] = useState('')
  const [devToken, setDevToken] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (event) => {
    event.preventDefault()
    if (busy) return
    setError('')
    if (!isValidEmail(email)) {
      setError('Enter a valid email address.')
      return
    }
    setBusy(true)
    try {
      const data = await requestPasswordReset(email)
      setMessage(data.message)
      setDevToken(data.dev_token || '')
    } catch (err) {
      setError(err.normalizedMessage)
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthLayout
      title="Reset your password"
      subtitle="Enter your email and we'll send you a secure reset token to paste into the next screen."
      footer={<Button variant="ghost" to="/login" className="px-0 py-0">Back to login</Button>}
    >
      <form onSubmit={submit} className="space-y-4">
        {message && <Alert type="success">{message}</Alert>}
        {devToken && (
          <Alert type="info">
            Development mode: copy token <strong className="break-all">{devToken}</strong>.{' '}
            <Button
              variant="ghost"
              className="px-0 py-0"
              onClick={() => navigate('/reset-password', { state: { token: devToken } })}
            >
              Continue
            </Button>
          </Alert>
        )}
        {error && <Alert type="error">{error}</Alert>}

        <Field label="Email address" htmlFor="forgot-email">
          <input
            id="forgot-email"
            type="email"
            className={inputClass}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            autoComplete="email"
          />
        </Field>

        <Button type="submit" className="w-full py-3" disabled={busy}>
          {busy ? <><Loader2 size={17} className="animate-spin" /> Sending…</> : 'Send reset instructions'}
        </Button>
      </form>
    </AuthLayout>
  )
}
