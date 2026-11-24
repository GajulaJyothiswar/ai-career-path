import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Edit3, ShieldAlert, Trash2 } from 'lucide-react'
import Button from '../../components/ui/Button'
import Card from '../../components/ui/Card'
import Alert from '../../components/ui/Alert'
import Field, { inputClass } from '../../components/ui/Field'
import Spinner from '../../components/ui/Spinner'
import { deleteAccount, getProfile } from '../../api/student'
import { useAuth } from '../../context/AuthContext'

function Section({ title, children, onEdit }) {
  return (
    <Card>
      <div className="flex items-center justify-between">
        <h2 className="text-base font-bold text-slate-900">{title}</h2>
        <Button variant="ghost" onClick={onEdit} className="px-2 py-1 text-xs"><Edit3 size={14} /> Edit</Button>
      </div>
      <div className="mt-4">{children}</div>
    </Card>
  )
}

function Detail({ label, value }) {
  return (
    <div>
      <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">{label}</p>
      <p className="mt-1 text-sm text-slate-800">{value || 'Not provided'}</p>
    </div>
  )
}

function TagList({ items }) {
  if (!items?.length) return <p className="text-sm text-slate-500">Nothing selected yet.</p>
  return (
    <div className="flex flex-wrap gap-2">
      {items.map((item) => (
        <span key={item} className="rounded-full bg-ink-50 px-3 py-1 text-xs font-medium text-ink-700">{item}</span>
      ))}
    </div>
  )
}

export default function Profile() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [profile, setProfile] = useState(null)
  const [error, setError] = useState('')
  const [showDelete, setShowDelete] = useState(false)
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [deleteError, setDeleteError] = useState('')

  useEffect(() => {
    getProfile().then(setProfile).catch((err) => setError(err.normalizedMessage))
  }, [])

  const confirmDelete = async () => {
    setBusy(true)
    setDeleteError('')
    try {
      await deleteAccount(password)
      await logout()
      navigate('/')
    } catch (err) {
      setDeleteError(err.normalizedMessage)
    } finally {
      setBusy(false)
    }
  }

  if (error) return <Alert type="error">{error}</Alert>
  if (!profile) return <Spinner label="Loading your profile…" />

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">My profile</h1>
          <p className="mt-1 text-sm text-slate-600">Review your answers and keep them up to date.</p>
        </div>
        <Button to="/student/questionnaire"><Edit3 size={16} /> Edit questionnaire</Button>
      </div>

      <Card className="bg-gradient-to-br from-ink-600 to-ink-800 text-white">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-sm text-ink-100">Profile completion</p>
            <p className="mt-1 text-3xl font-bold">{profile.profile_completion}%</p>
          </div>
          <div className="min-w-[200px] flex-1">
            <div className="h-2.5 overflow-hidden rounded-full bg-white/20">
              <div className="h-full rounded-full bg-mint-300 transition-all" style={{ width: `${profile.profile_completion}%` }} />
            </div>
            <p className="mt-2 text-xs text-ink-100">
              {profile.onboarding_completed ? 'Your profile is ready for recommendations.' : 'Finish the questionnaire to unlock recommendations.'}
            </p>
          </div>
        </div>
      </Card>

      <div className="grid gap-5 md:grid-cols-2">
        <Section title="Personal information" onEdit={() => navigate('/student/questionnaire')}>
          <div className="grid grid-cols-2 gap-4">
            <Detail label="Full name" value={user?.full_name} />
            <Detail label="Email" value={user?.email} />
            <Detail label="Age" value={profile.age} />
            <Detail label="State" value={profile.state} />
            <Detail label="District" value={profile.district} />
            <Detail label="Language" value={profile.preferred_language} />
          </div>
        </Section>

        <Section title="Academic information" onEdit={() => navigate('/student/questionnaire')}>
          <div className="grid grid-cols-2 gap-4">
            <Detail label="Class 10 percentage" value={profile.tenth_percentage} />
            <Detail label="Board" value={profile.education_board} />
            <Detail label="School type" value={profile.school_type} />
          </div>
        </Section>

        <Section title="Interests" onEdit={() => navigate('/student/questionnaire')}>
          <TagList items={profile.interests} />
          {profile.additional_interests && <p className="mt-3 text-sm text-slate-600">Also: {profile.additional_interests}</p>}
        </Section>

        <Section title="Strengths" onEdit={() => navigate('/student/questionnaire')}>
          <TagList items={profile.strengths} />
        </Section>

        <Section title="Existing skills" onEdit={() => navigate('/student/questionnaire')}>
          <TagList items={profile.skills} />
        </Section>

        <Section title="Learning preferences" onEdit={() => navigate('/student/questionnaire')}>
          <div className="grid grid-cols-2 gap-4">
            <Detail label="Style" value={profile.learning_preference} />
            <Detail label="Higher education" value={profile.higher_education_interest} />
            <Detail label="Duration" value={profile.preferred_study_duration} />
            <Detail label="Budget" value={profile.budget_preference} />
            <Detail label="Location" value={profile.preferred_study_location} />
            <Detail label="Relocate" value={profile.willing_to_relocate == null ? 'Not provided' : profile.willing_to_relocate ? 'Yes' : 'No'} />
          </div>
        </Section>
      </div>

      <Card className="border-rose-200">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="flex items-center gap-2 font-bold text-slate-900"><ShieldAlert size={18} className="text-rose-600" /> Privacy and data</h2>
            <p className="mt-1 text-sm text-slate-600">You can permanently delete your account and associated profile data.</p>
          </div>
          <Button variant="secondary" onClick={() => setShowDelete(true)} className="border-rose-200 text-rose-700 hover:bg-rose-50">
            <Trash2 size={16} /> Delete account
          </Button>
        </div>
      </Card>

      {showDelete && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-slate-900/40 p-4" role="dialog" aria-modal="true">
          <Card className="w-full max-w-md">
            <h2 className="text-lg font-bold text-slate-900">Delete your account?</h2>
            <p className="mt-2 text-sm text-slate-600">This removes your profile, recommendations, reports and roadmaps. This cannot be undone.</p>
            {deleteError && <div className="mt-3"><Alert type="error">{deleteError}</Alert></div>}
            <div className="mt-4">
              <Field label="Confirm with your password" htmlFor="delete-password">
                <input id="delete-password" type="password" className={inputClass} value={password} onChange={(e) => setPassword(e.target.value)} />
              </Field>
            </div>
            <div className="mt-6 flex justify-end gap-2">
              <Button variant="secondary" onClick={() => { setShowDelete(false); setPassword(''); setDeleteError('') }}>Cancel</Button>
              <Button onClick={confirmDelete} disabled={busy || !password} className="bg-rose-600 hover:bg-rose-700">
                {busy ? 'Deleting…' : 'Yes, delete my data'}
              </Button>
            </div>
          </Card>
        </div>
      )}
    </div>
  )
}
