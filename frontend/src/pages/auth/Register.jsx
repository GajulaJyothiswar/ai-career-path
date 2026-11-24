import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Check, Loader2, X } from 'lucide-react'
import AuthLayout from './AuthLayout'
import Button from '../../components/ui/Button'
import Alert from '../../components/ui/Alert'
import Field, { inputClass } from '../../components/ui/Field'
import { useAuth } from '../../context/AuthContext'
import { passwordChecks, passwordScore } from '../../utils/password'
import { isValidEmail } from '../../utils/validation'

export default function Register() {
  const navigate = useNavigate()
  const { register, error: authError, setError } = useAuth()
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    password: '',
    confirm_password: '',
    consent_data_collection: false,
  })
  const [errors, setErrors] = useState({})
  const [submitting, setSubmitting] = useState(false)

  const update = (field, value) => {
    setForm((prev) => ({ ...prev, [field]: value }))
    setErrors((prev) => ({ ...prev, [field]: undefined }))
    setError(null)
  }

  const validate = () => {
    const next = {}
    if (form.full_name.trim().length < 2) next.full_name = 'Enter your full name.'
    if (!isValidEmail(form.email)) next.email = 'Enter a valid email address.'
    const score = passwordScore(form.password)
    if (score < 5) next.password = 'Please satisfy every password requirement.'
    if (form.password !== form.confirm_password) next.confirm_password = 'Passwords do not match.'
    if (!form.consent_data_collection) next.consent = 'Consent is required to create your profile.'
    setErrors(next)
    return Object.keys(next).length === 0
  }

  const submit = async (event) => {
    event.preventDefault()
    if (!validate()) return
    setSubmitting(true)
    try {
      const data = await register(form)
      navigate('/verify-email', {
        state: { email: data.email, devOtp: data.dev_otp },
      })
    } catch {
      // Error is surfaced from AuthContext below.
    } finally {
      setSubmitting(false)
    }
  }

  const checks = passwordChecks(form.password)

  return (
    <AuthLayout
      title="Create your student account"
      subtitle="Free, private, and designed for students after Class 10."
      footer={
        <>
          Already registered? <Button variant="ghost" to="/login" className="px-0 py-0">Log in</Button>
        </>
      }
    >
      <form onSubmit={submit} className="space-y-4" noValidate>
        {authError && <Alert type="error">{authError}</Alert>}

        <Field label="Full name" htmlFor="full_name" error={errors.full_name}>
          <input
            id="full_name"
            className={inputClass}
            value={form.full_name}
            onChange={(e) => update('full_name', e.target.value)}
            placeholder="e.g. Aarav Sharma"
            autoComplete="name"
          />
        </Field>

        <Field
          label="Email address"
          htmlFor="email"
          error={errors.email}
          hint="Gmail, Outlook, Yahoo, college or any other valid email is accepted."
        >
          <input
            id="email"
            type="email"
            className={inputClass}
            value={form.email}
            onChange={(e) => update('email', e.target.value)}
            placeholder="you@example.com"
            autoComplete="email"
          />
        </Field>

        <Field label="Password" htmlFor="password" error={errors.password}>
          <input
            id="password"
            type="password"
            className={inputClass}
            value={form.password}
            onChange={(e) => update('password', e.target.value)}
            placeholder="Create a strong password"
            autoComplete="new-password"
          />
        </Field>

        <ul className="grid grid-cols-1 gap-1.5 rounded-xl bg-slate-100/70 p-3 text-xs sm:grid-cols-2">
          {checks.map((check) => (
            <li key={check.label} className={`flex items-center gap-1.5 ${check.ok ? 'text-mint-700' : 'text-slate-500'}`}>
              {check.ok ? <Check size={13} /> : <X size={13} />} {check.label}
            </li>
          ))}
        </ul>

        <Field label="Confirm password" htmlFor="confirm_password" error={errors.confirm_password}>
          <input
            id="confirm_password"
            type="password"
            className={inputClass}
            value={form.confirm_password}
            onChange={(e) => update('confirm_password', e.target.value)}
            placeholder="Re-enter your password"
            autoComplete="new-password"
          />
        </Field>

        <div>
          <label className="flex items-start gap-2.5 text-sm text-slate-600">
            <input
              type="checkbox"
              className="mt-0.5 h-4 w-4 rounded border-slate-300 text-ink-600 focus:ring-ink-500"
              checked={form.consent_data_collection}
              onChange={(e) => update('consent_data_collection', e.target.checked)}
            />
            <span>
              I consent to PathFinderAI storing my profile information to generate guidance.
              I can request removal of my data later.
            </span>
          </label>
          {errors.consent && <p className="mt-1 text-xs font-medium text-rose-600">{errors.consent}</p>}
        </div>

        <Button type="submit" className="w-full py-3" disabled={submitting}>
          {submitting ? <><Loader2 size={17} className="animate-spin" /> Creating account…</> : 'Create account'}
        </Button>

        <p className="text-center text-xs leading-relaxed text-slate-400">
          Counsellor and admin accounts are created by an administrator, not through public registration.
        </p>
      </form>
    </AuthLayout>
  )
}
