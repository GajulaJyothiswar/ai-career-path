import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import Alert from '../../components/ui/Alert'
import Button from '../../components/ui/Button'
import Card from '../../components/ui/Card'
import Field, { inputClass } from '../../components/ui/Field'
import AuthLayout from './AuthLayout'
import { useAuth } from '../../context/AuthContext'
import { acceptInvitation, previewInvitation, registerWithInvitation } from '../../api/onboarding'
import { isInvitationActive } from '../../utils/onboarding'

function message(error) {
  return error?.normalizedMessage || error?.response?.data?.error?.message || 'Something went wrong.'
}

export default function Invitation() {
  const { code } = useParams()
  const navigate = useNavigate()
  const { user, refresh } = useAuth()
  const [invitation, setInvitation] = useState(null)
  const [mode, setMode] = useState(user ? 'accept' : 'register')
  const [error, setError] = useState('')
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    password: '',
    confirm_password: '',
    school_participation: true,
    data_sharing: true,
    counsellor_access: false,
  })

  useEffect(() => {
    previewInvitation(code)
      .then(setInvitation)
      .catch((err) => setError(message(err)))
  }, [code])

  useEffect(() => {
    // A logged-in visitor must join with their existing identity; registering
    // again would fail the invitation's email binding.
    if (user) setMode('accept')
  }, [user])

  const submit = async (event) => {
    event.preventDefault()
    setError('')
    try {
      if (mode === 'register') {
        await registerWithInvitation(code, form)
      } else {
        await acceptInvitation(code, form)
      }
      await refresh()
      navigate(user?.role === 'student' ? '/student/dashboard' : '/login')
    } catch (err) {
      setError(message(err))
    }
  }

  return (
    <AuthLayout title="School invitation" subtitle="Review the invitation before joining.">
      {error && <div className="mb-4"><Alert type="error">{error}</Alert></div>}
      {!invitation ? (
        <Alert type="info">Loading invitation…</Alert>
      ) : (
        <Card>
          <h2 className="text-lg font-bold text-slate-900">Invitation to {invitation.institution_name}</h2>
          <p className="mt-1 text-sm text-slate-600">
            Role: <strong className="capitalize">{invitation.membership_role}</strong> · For: {invitation.email_hint} · Expires: {new Date(invitation.expires_at).toLocaleString()}
          </p>
          {!isInvitationActive(invitation) && (
            <div className="mt-4"><Alert type="error">This invitation is no longer active.</Alert></div>
          )}

          {isInvitationActive(invitation) && (
            <form onSubmit={submit} className="mt-5 space-y-4">
              {!user && (
                <div className="flex gap-2">
                  <Button type="button" variant={mode === 'register' ? 'primary' : 'secondary'} onClick={() => setMode('register')}>Create account</Button>
                  <Button type="button" variant={mode === 'accept' ? 'primary' : 'secondary'} onClick={() => setMode('accept')}>I have an account</Button>
                </div>
              )}
              {mode === 'register' && (
                <Field label="Full name">
                  <input className={inputClass} value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} required />
                </Field>
              )}
              {mode === 'accept' && (
                <Field label="Email">
                  <input type="email" className={inputClass} value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required />
                </Field>
              )}
              {(mode === 'register' || !user) && (
                <Field label="Password">
                  <input type="password" className={inputClass} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required />
                </Field>
              )}
              {mode === 'register' && (
                <Field label="Confirm password">
                  <input type="password" className={inputClass} value={form.confirm_password} onChange={(e) => setForm({ ...form, confirm_password: e.target.value })} required />
                </Field>
              )}
              {invitation.membership_role === 'student' && (
                <div className="space-y-2">
                  {[
                    ['school_participation', 'I consent to participate in this school'],
                    ['data_sharing', 'I consent to limited progress data sharing'],
                    ['counsellor_access', 'Allow assigned counsellors to view my profile'],
                  ].map(([key, label]) => (
                    <label key={key} className="flex items-start gap-2 text-sm text-slate-700">
                      <input type="checkbox" className="mt-0.5" checked={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.checked })} />
                      {label}
                    </label>
                  ))}
                </div>
              )}
              <Button type="submit">
                {mode === 'register' ? 'Create account and join' : 'Join school'}
              </Button>
            </form>
          )}
        </Card>
      )}
    </AuthLayout>
  )
}
