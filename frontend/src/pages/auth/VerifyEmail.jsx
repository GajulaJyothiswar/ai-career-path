import { useEffect, useState } from 'react'
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { Loader2, MailCheck } from 'lucide-react'
import AuthLayout from './AuthLayout'
import Button from '../../components/ui/Button'
import Alert from '../../components/ui/Alert'
import Field, { inputClass } from '../../components/ui/Field'
import { useAuth } from '../../context/AuthContext'

export default function VerifyEmail() {
  const location = useLocation()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const { verifyEmail, resendOtp } = useAuth()

  const email = location.state?.email || params.get('email') || ''
  const [otp, setOtp] = useState(location.state?.devOtp || '')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [seconds, setSeconds] = useState(0)

  useEffect(() => {
    if (seconds <= 0) return undefined
    const timer = setTimeout(() => setSeconds((value) => value - 1), 1000)
    return () => clearTimeout(timer)
  }, [seconds])

  const submit = async (event) => {
    event.preventDefault()
    setError('')
    if (!/^\d{6}$/.test(otp)) {
      setError('Enter the 6-digit code from your email.')
      return
    }
    setBusy(true)
    try {
      await verifyEmail(email, otp)
      navigate('/login', { state: { message: 'Email verified. You can log in now.' } })
    } catch (err) {
      setError(err.normalizedMessage)
    } finally {
      setBusy(false)
    }
  }

  const resend = async () => {
    setError('')
    setMessage('')
    try {
      const data = await resendOtp(email)
      setMessage(data.message)
      setSeconds(data.retry_after_seconds || 60)
      if (data.dev_otp) setOtp(data.dev_otp)
    } catch (err) {
      setError(err.normalizedMessage)
    }
  }

  return (
    <AuthLayout
      title="Verify your email"
      subtitle={`We sent a 6-digit code to ${email || 'your email address'}.`}
      footer={<Button variant="ghost" to="/register" className="px-0 py-0">Use a different email</Button>}
    >
      <form onSubmit={submit} className="space-y-4">
        {location.state?.devOtp && (
          <Alert type="info">
            Development mode: your code is <strong className="tracking-widest">{location.state.devOtp}</strong>.
            It is also printed in the Flask terminal.
          </Alert>
        )}
        {message && <Alert type="success">{message}</Alert>}
        {error && <Alert type="error">{error}</Alert>}

        <Field label="Verification code" htmlFor="otp" error={error && error.includes('digit') ? error : undefined}>
          <input
            id="otp"
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={6}
            className={`${inputClass} text-center text-2xl font-bold tracking-[0.5em]`}
            placeholder="000000"
            value={otp}
            onChange={(event) => setOtp(event.target.value.replace(/\D/g, '').slice(0, 6))}
          />
        </Field>

        <Button type="submit" className="w-full py-3" disabled={busy || !email}>
          {busy ? <><Loader2 size={17} className="animate-spin" /> Verifying…</> : <><MailCheck size={17} /> Verify email</>}
        </Button>

        <div className="text-center text-sm text-slate-500">
          Didn't receive it?{' '}
          <button
            type="button"
            onClick={resend}
            disabled={seconds > 0 || !email}
            className="font-semibold text-ink-600 hover:underline disabled:cursor-not-allowed disabled:text-slate-400"
          >
            {seconds > 0 ? `Resend in ${seconds}s` : 'Resend code'}
          </button>
        </div>
      </form>
    </AuthLayout>
  )
}
