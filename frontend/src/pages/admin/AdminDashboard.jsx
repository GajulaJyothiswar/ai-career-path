import { useEffect, useState } from 'react'
import { Activity, BookOpen, ClipboardList, ShieldCheck, Users } from 'lucide-react'
import Alert from '../../components/ui/Alert'
import Button from '../../components/ui/Button'
import Card from '../../components/ui/Card'
import PageHeader from '../../components/ui/PageHeader'
import Spinner from '../../components/ui/Spinner'
import {
  assignCounsellor,
  createCounsellor,
  getAdminActivity,
  getAdminOverview,
  getAdminStudent,
  getAdminStudents,
  getCounsellors,
  removeAssignment,
  setUserStatus,
} from '../../api/admin'
import CatalogueManager from './CatalogueManager'

const TABS = [
  { id: 'students', label: 'Students', icon: Users },
  { id: 'counsellors', label: 'Counsellors', icon: ShieldCheck },
  { id: 'catalogue', label: 'Catalogue', icon: BookOpen },
  { id: 'activity', label: 'Activity', icon: Activity },
]

function StatCard({ label, value, icon: Icon }) {
  return (
    <Card className="flex items-center justify-between gap-4">
      <div>
        <p className="text-xs font-bold uppercase tracking-wider text-slate-400">{label}</p>
        <p className="mt-1 text-2xl font-bold text-slate-900">{value ?? '—'}</p>
      </div>
      <span className="grid h-10 w-10 place-items-center rounded-xl bg-ink-50 text-ink-600"><Icon size={19} /></span>
    </Card>
  )
}

export default function AdminDashboard() {
  const [tab, setTab] = useState('students')
  const [overview, setOverview] = useState(null)
  const [students, setStudents] = useState([])
  const [counsellors, setCounsellors] = useState([])
  const [activity, setActivity] = useState([])
  const [selectedStudent, setSelectedStudent] = useState(null)
  const [search, setSearch] = useState('')
  const [form, setForm] = useState({ full_name: '', email: '', password: '', confirm_password: '', specialization: '' })
  const [assignment, setAssignment] = useState({ student_profile_id: '', counsellor_profile_id: '' })
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  const refresh = async () => {
    try {
      const [overviewData, studentData, counsellorData, activityData] = await Promise.all([
        getAdminOverview(), getAdminStudents({ q: search, per_page: 50 }), getCounsellors(), getAdminActivity({ per_page: 50 }),
      ])
      setOverview(overviewData.overview)
      setStudents(studentData.students)
      const counsellorsWithProfiles = counsellorData.filter((item) => item.profile)
      setCounsellors(counsellorsWithProfiles)
      setActivity(activityData.activity)
      if (counsellorsWithProfiles.length && !assignment.counsellor_profile_id) {
        setAssignment((value) => ({ ...value, counsellor_profile_id: String(counsellorsWithProfiles[0].profile.id) }))
      }
      if (studentData.students.length && !assignment.student_profile_id) {
        setAssignment((value) => ({ ...value, student_profile_id: String(studentData.students[0].id) }))
      }
    } catch (err) {
      setError(err.normalizedMessage)
    }
  }

  useEffect(() => { refresh() }, [])

  useEffect(() => {
    if (!overview) return undefined
    const timer = setTimeout(async () => {
      try {
        const data = await getAdminStudents({ q: search, per_page: 50 })
        setStudents(data.students)
      } catch (err) {
        setError(err.normalizedMessage)
      }
    }, 250)
    return () => clearTimeout(timer)
  }, [search, overview])

  const openStudent = async (id) => {
    setError('')
    try {
      const data = await getAdminStudent(id)
      setSelectedStudent(data)
    } catch (err) {
      setError(err.normalizedMessage)
    }
  }

  const submitCounsellor = async (event) => {
    event.preventDefault()
    setError('')
    setMessage('')
    try {
      const data = await createCounsellor(form)
      setMessage(`${data.counsellor.full_name} can now log in with the password you set.`)
      setForm({ full_name: '', email: '', password: '', confirm_password: '', specialization: '' })
      refresh()
    } catch (err) {
      setError(err.normalizedMessage)
    }
  }

  const submitAssignment = async (event) => {
    event.preventDefault()
    setError('')
    try {
      const data = await assignCounsellor({
        student_profile_id: Number(assignment.student_profile_id),
        counsellor_profile_id: Number(assignment.counsellor_profile_id),
      })
      setMessage(data.message)
      refresh()
    } catch (err) {
      setError(err.normalizedMessage)
    }
  }

  const changeStatus = async (user) => {
    try {
      await setUserStatus(user.id, !user.is_active)
      refresh()
    } catch (err) {
      setError(err.normalizedMessage)
    }
  }

  return (
    <div>
      <PageHeader
        title="Administration"
        subtitle="Manage accounts, assignments and the indicative career catalogue. Privileged accounts are never created through public registration."
      />

      {error && <Alert type="error">{error}</Alert>}
      {message && <div className="mt-4"><Alert type="success">{message}</Alert></div>}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Users" value={overview?.users} icon={Users} />
        <StatCard label="Students" value={overview?.students} icon={ClipboardList} />
        <StatCard label="Careers" value={overview?.careers} icon={BookOpen} />
        <StatCard label="Recommendations" value={overview?.recommendations} icon={Activity} />
      </div>

      <div className="mt-6 flex flex-wrap gap-2">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold ${tab === id ? 'bg-ink-600 text-white' : 'border border-slate-200 bg-white text-slate-600'}`}
          >
            <Icon size={16} /> {label}
          </button>
        ))}
      </div>

      {!overview ? <div className="mt-6"><Spinner label="Loading administration data…" /></div> : (
        <div className="mt-6">
          {tab === 'students' && (
            <div className="grid gap-5 lg:grid-cols-[1fr_380px]">
              <Card>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h2 className="text-lg font-bold text-slate-900">Students</h2>
                  <input
                    value={search}
                    onChange={(event) => setSearch(event.target.value)}
                    placeholder="Search name or email"
                    className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
                  />
                </div>
                <div className="mt-4 overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="text-xs uppercase tracking-wide text-slate-400">
                      <tr><th className="pb-2">Student</th><th className="pb-2">Completion</th><th className="pb-2">Status</th><th className="pb-2" /></tr>
                    </thead>
                    <tbody>
                      {students.map((item) => (
                        <tr key={item.id} className="border-t border-slate-100">
                          <td className="py-3">
                            <p className="font-semibold text-slate-800">{item.user.full_name}</p>
                            <p className="text-xs text-slate-500">{item.user.email}</p>
                          </td>
                          <td className="py-3">
                            <p>{item.profile_completion}%</p>
                            {item.counsellors?.length > 0 && (
                              <p className="mt-1 text-[11px] text-slate-400">
                                {item.counsellors.filter((entry) => entry.is_active).map((entry) => entry.counsellor_name).join(', ') || 'No active counsellor'}
                              </p>
                            )}
                          </td>
                          <td className="py-3">
                            <span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${item.user.is_active ? 'bg-mint-50 text-mint-700' : 'bg-rose-50 text-rose-700'}`}>
                              {item.user.is_active ? 'Active' : 'Inactive'}
                            </span>
                          </td>
                          <td className="py-3 text-right">
                            <Button variant="ghost" className="px-2 py-1 text-xs" onClick={() => openStudent(item.id)}>View</Button>
                            <Button variant="ghost" className="px-2 py-1 text-xs" onClick={() => changeStatus(item.user)}>
                              {item.user.is_active ? 'Deactivate' : 'Activate'}
                            </Button>
                          </td>
                        </tr>
                      ))}
                      {students.length === 0 && <tr><td colSpan={4} className="py-6 text-center text-slate-500">No students found.</td></tr>}
                    </tbody>
                  </table>
                </div>
              </Card>

              <Card>
                <h2 className="text-lg font-bold text-slate-900">Student detail</h2>
                {!selectedStudent && <p className="mt-3 text-sm text-slate-500">Select a student to review their activity.</p>}
                {selectedStudent && (
                  <div className="mt-3 space-y-4 text-sm">
                    <div><p className="text-xs font-bold uppercase text-slate-400">Profile</p><p className="mt-1">{selectedStudent.profile.state || '—'} · Class 10: {selectedStudent.profile.tenth_percentage ?? '—'}%</p></div>
                    <div><p className="text-xs font-bold uppercase text-slate-400">Interests</p><p className="mt-1">{selectedStudent.profile.interests?.join(', ') || '—'}</p></div>
                    <div><p className="text-xs font-bold uppercase text-slate-400">Recommendations</p><p className="mt-1">{selectedStudent.recommendations.length} generated</p></div>
                    <div><p className="text-xs font-bold uppercase text-slate-400">Roadmaps</p><p className="mt-1">{selectedStudent.roadmaps.map((item) => `${item.career?.name}: ${item.progress_percent}%`).join(' · ') || '—'}</p></div>
                    <div>
                      <p className="text-xs font-bold uppercase text-slate-400">Counsellors</p>
                      {selectedStudent.student.counsellors?.length ? selectedStudent.student.counsellors.map((entry) => (
                        <div key={entry.id} className="mt-1 flex items-center justify-between gap-2">
                          <span>{entry.counsellor_name} {entry.is_active ? '' : '(inactive)'}</span>
                          <Button variant="ghost" className="px-1 py-0.5 text-[11px]" onClick={async () => {
                            try { await removeAssignment(entry.id); openStudent(selectedStudent.student.id); refresh() } catch (err) { setError(err.normalizedMessage) }
                          }}>Remove</Button>
                        </div>
                      )) : <p className="mt-1">—</p>}
                    </div>
                  </div>
                )}
              </Card>
            </div>
          )}

          {tab === 'counsellors' && (
            <div className="grid gap-5 lg:grid-cols-2">
              <Card>
                <h2 className="text-lg font-bold text-slate-900">Create counsellor</h2>
                <form className="mt-4 space-y-3" onSubmit={submitCounsellor}>
                  <input className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" placeholder="Full name" value={form.full_name} onChange={(event) => setForm({ ...form, full_name: event.target.value })} required />
                  <input className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" type="email" placeholder="Email" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} required />
                  <input className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" placeholder="Specialization" value={form.specialization} onChange={(event) => setForm({ ...form, specialization: event.target.value })} />
                  <input className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" type="password" placeholder="Password" value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} required />
                  <input className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" type="password" placeholder="Confirm password" value={form.confirm_password} onChange={(event) => setForm({ ...form, confirm_password: event.target.value })} required />
                  <Button type="submit">Create account</Button>
                </form>
              </Card>

              <div className="space-y-5">
                <Card>
                  <h2 className="text-lg font-bold text-slate-900">Assign a counsellor</h2>
                  <form className="mt-4 space-y-3" onSubmit={submitAssignment}>
                    <select className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" value={assignment.student_profile_id} onChange={(event) => setAssignment({ ...assignment, student_profile_id: event.target.value })}>
                      <option value="">Select student…</option>
                      {students.map((item) => <option key={item.id} value={item.id}>{item.user.full_name}</option>)}
                    </select>
                    <select className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" value={assignment.counsellor_profile_id} onChange={(event) => setAssignment({ ...assignment, counsellor_profile_id: event.target.value })}>
                      <option value="">Select counsellor…</option>
                      {counsellors.filter((item) => item.profile).map((item) => <option key={item.profile.id} value={item.profile.id}>{item.user.full_name}</option>)}
                    </select>
                    <Button type="submit" disabled={!assignment.student_profile_id || !assignment.counsellor_profile_id}>Save assignment</Button>
                  </form>
                </Card>

                <Card>
                  <h2 className="text-lg font-bold text-slate-900">Counsellors</h2>
                  <div className="mt-3 space-y-3">
                    {counsellors.map((item) => (
                      <div key={item.user.id} className="rounded-xl border border-slate-100 p-3 text-sm">
                        <p className="font-semibold text-slate-800">{item.user.full_name}</p>
                        <p className="text-xs text-slate-500">{item.user.email} · {item.profile?.specialization || 'General'}</p>
                        <p className="mt-1 text-xs text-slate-500">{item.active_assignments} active assignment(s)</p>
                      </div>
                    ))}
                    {counsellors.length === 0 && <p className="text-sm text-slate-500">No counsellors yet.</p>}
                  </div>
                </Card>
              </div>
            </div>
          )}

          {tab === 'catalogue' && (
            <div>
              <Card>
                <p className="text-xs text-slate-500">
                  Default records are indicative. Mark a record verified only after reviewing an authoritative source.
                  Deleting a career with student history is blocked; deactivate it instead.
                </p>
              </Card>
              <div className="mt-5">
                <CatalogueManager onMessage={setMessage} onError={setError} onChanged={refresh} />
              </div>
            </div>
          )}

          {tab === 'activity' && (
            <Card>
              <h2 className="text-lg font-bold text-slate-900">Recent activity</h2>
              <div className="mt-4 divide-y divide-slate-100">
                {activity.map((item) => (
                  <div key={item.id} className="flex items-center justify-between gap-4 py-3 text-sm">
                    <span className="font-medium text-slate-700">{item.action.replaceAll('_', ' ')}</span>
                    <span className="text-xs text-slate-400">{item.created_at ? new Date(item.created_at).toLocaleString() : '—'}</span>
                  </div>
                ))}
                {activity.length === 0 && <p className="py-4 text-sm text-slate-500">No activity recorded yet.</p>}
              </div>
            </Card>
          )}
        </div>
      )}
    </div>
  )
}
