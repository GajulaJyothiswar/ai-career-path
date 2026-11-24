import { useCallback, useEffect, useState } from 'react'
import { Building2, RefreshCw } from 'lucide-react'
import Alert from '../../components/ui/Alert'
import Button from '../../components/ui/Button'
import Card from '../../components/ui/Card'
import Field, { inputClass } from '../../components/ui/Field'
import PageHeader from '../../components/ui/PageHeader'
import { getActiveTenant, setActiveTenant } from '../../api/tenants'
import {
  addInstitutionAdmin,
  createInvitation,
  getInstitutionActivity,
  getInstitutionMembers,
  getInstitutionPrivacyRequests,
  getInstitutionProfile,
  getInstitutionSummary,
  getInstitutions,
  listInvitations,
  registerInstitution,
  reviewInstitution,
  revokeInvitation,
  updateInstitutionMember,
  reviewPrivacyRequest,
} from '../../api/onboarding'

const TABS = [
  { id: 'review', label: 'Institution review' },
  { id: 'workspace', label: 'School workspace' },
]

function message(error) {
  return error?.normalizedMessage || error?.response?.data?.error?.message || 'Something went wrong.'
}

export default function Schools() {
  const [tab, setTab] = useState('review')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [institutions, setInstitutions] = useState([])
  const [activeInstitution, setActiveInstitution] = useState(null)
  const [registration, setRegistration] = useState({
    name: '',
    code: '',
    contact_email: '',
    state: '',
  })
  const [adminEmail, setAdminEmail] = useState({})
  const [reviewNotes, setReviewNotes] = useState({})
  const [workspace, setWorkspace] = useState({
    profile: null,
    summary: null,
    members: [],
    invitations: [],
    privacyRequests: [],
    activity: [],
  })
  const [invite, setInvite] = useState({ email: '', membership_role: 'student' })
  const [createdCode, setCreatedCode] = useState('')

  const loadInstitutions = useCallback(async () => {
    const [list, active] = await Promise.all([getInstitutions(), getActiveTenant()])
    setInstitutions(list.institutions || [])
    setActiveInstitution(active.active_institution)
  }, [])

  const loadWorkspace = useCallback(async () => {
    const [profile, summary, members, invitations, privacyRequests, activity] = await Promise.all([
      getInstitutionProfile(),
      getInstitutionSummary(),
      getInstitutionMembers(),
      listInvitations(),
      getInstitutionPrivacyRequests(),
      getInstitutionActivity(),
    ])
    setWorkspace({ profile, summary, members, invitations, privacyRequests, activity: activity.activity || [] })
  }, [])

  useEffect(() => {
    loadInstitutions().catch((err) => setError(message(err)))
  }, [loadInstitutions])

  useEffect(() => {
    if (tab !== 'workspace' || !activeInstitution) return
    loadWorkspace().catch((err) => setError(message(err)))
  }, [tab, activeInstitution, loadWorkspace])

  const run = async (action, successMessage) => {
    setError('')
    setNotice('')
    try {
      await action()
      if (successMessage) setNotice(successMessage)
    } catch (err) {
      setError(message(err))
    }
  }

  const submitRegistration = (event) => {
    event.preventDefault()
    run(async () => {
      await registerInstitution(registration)
      setRegistration({ name: '', code: '', contact_email: '', state: '' })
      await loadInstitutions()
    }, 'Institution submitted for verification.')
  }

  const changeVerification = (institutionId, status) =>
    run(async () => {
      await reviewInstitution(institutionId, {
        verification_status: status,
        verification_notes: reviewNotes[institutionId] || '',
      })
      await loadInstitutions()
      if (activeInstitution?.id === institutionId) {
        const active = await getActiveTenant()
        setActiveInstitution(active.active_institution)
        if (active.active_institution) await loadWorkspace()
      }
    }, `Institution marked ${status}.`)

  const selectSchool = (institutionId) =>
    run(async () => {
      await setActiveTenant(institutionId)
      const active = await getActiveTenant()
      setActiveInstitution(active.active_institution)
      await loadWorkspace()
    }, 'Active school updated.')

  const submitInvite = (event) => {
    event.preventDefault()
    run(async () => {
      const created = await createInvitation(invite)
      setCreatedCode(created.code)
      setInvite({ email: '', membership_role: 'student' })
      await loadWorkspace()
    }, 'Invitation created. Copy the one-time code below.')
  }

  return (
    <div>
      <PageHeader
        title="Schools"
        subtitle="Register institutions, review verification requests and manage the active school workspace."
        actions={
          <Button variant="secondary" onClick={() => { loadInstitutions().catch((err) => setError(message(err))); loadWorkspace().catch(() => {}) }}>
            <RefreshCw size={16} /> Refresh
          </Button>
        }
      />

      {error && <div className="mb-4"><Alert type="error">{error}</Alert></div>}
      {notice && <div className="mb-4"><Alert type="success">{notice}</Alert></div>}

      <div className="mb-6 flex gap-2">
        {TABS.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setTab(item.id)}
            className={`rounded-xl px-4 py-2 text-sm font-semibold ${tab === item.id ? 'bg-ink-600 text-white' : 'bg-white text-slate-600 ring-1 ring-slate-200'}`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {tab === 'review' && (
        <div className="grid gap-6 lg:grid-cols-[minmax(0,360px)_1fr]">
          <Card>
            <h2 className="mb-4 flex items-center gap-2 text-lg font-bold text-slate-900">
              <Building2 size={18} /> Register institution
            </h2>
            <form onSubmit={submitRegistration} className="space-y-4">
              <Field label="Institution name">
                <input className={inputClass} value={registration.name} onChange={(e) => setRegistration({ ...registration, name: e.target.value })} required />
              </Field>
              <Field label="Code" hint="3-50 letters, numbers, hyphens or underscores">
                <input className={inputClass} value={registration.code} onChange={(e) => setRegistration({ ...registration, code: e.target.value })} required />
              </Field>
              <Field label="Contact email">
                <input type="email" className={inputClass} value={registration.contact_email} onChange={(e) => setRegistration({ ...registration, contact_email: e.target.value })} required />
              </Field>
              <Field label="State">
                <input className={inputClass} value={registration.state} onChange={(e) => setRegistration({ ...registration, state: e.target.value })} />
              </Field>
              <Button type="submit">Submit for review</Button>
            </form>
          </Card>

          <div className="space-y-4">
            {institutions.length === 0 && <Alert>No institutions have been registered yet.</Alert>}
            {institutions.map((institution) => (
              <Card key={institution.id}>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 className="font-bold text-slate-900">{institution.name}</h3>
                    <p className="text-xs text-slate-500">{institution.code} · {institution.contact_email}</p>
                  </div>
                  <span className={`rounded-full px-3 py-1 text-xs font-semibold ${institution.verification_status === 'verified' ? 'bg-mint-50 text-mint-700' : 'bg-amber-50 text-amber-700'}`}>
                    {institution.verification_status}
                  </span>
                </div>
                <div className="mt-4 grid gap-3 sm:grid-cols-2">
                  <Field label="Review notes">
                    <input
                      className={inputClass}
                      value={reviewNotes[institution.id] || ''}
                      onChange={(e) => setReviewNotes({ ...reviewNotes, [institution.id]: e.target.value })}
                    />
                  </Field>
                  <Field label="Decision">
                    <select
                      className={inputClass}
                      defaultValue=""
                      onChange={(e) => e.target.value && changeVerification(institution.id, e.target.value)}
                    >
                      <option value="">Choose…</option>
                      <option value="verified">Verify</option>
                      <option value="rejected">Reject</option>
                      <option value="suspended">Suspend</option>
                    </select>
                  </Field>
                </div>
                <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-4">
                  <input
                    className={inputClass + ' max-w-xs'}
                    placeholder="Existing platform admin email"
                    value={adminEmail[institution.id] || ''}
                    onChange={(e) => setAdminEmail({ ...adminEmail, [institution.id]: e.target.value })}
                  />
                  <Button
                    variant="secondary"
                    onClick={() => run(async () => {
                      await addInstitutionAdmin(institution.id, adminEmail[institution.id])
                      setAdminEmail({ ...adminEmail, [institution.id]: '' })
                    }, 'Institution administrator granted.')}
                  >
                    Grant admin
                  </Button>
                  {institution.is_usable && (
                    <Button variant="ghost" onClick={() => selectSchool(institution.id)}>Set active</Button>
                  )}
                </div>
              </Card>
            ))}
          </div>
        </div>
      )}

      {tab === 'workspace' && (
        !activeInstitution ? (
          <Alert type="info">Select a verified school from the review tab or the header selector to open its workspace.</Alert>
        ) : (
          <div className="space-y-6">
            <Card>
              <h2 className="text-lg font-bold text-slate-900">{activeInstitution.name}</h2>
              <p className="text-xs text-slate-500">Verification: {activeInstitution.verification_status}</p>
              {workspace.summary && (
                <div className="mt-4 grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
                  {Object.entries(workspace.summary).map(([key, value]) => (
                    <div key={key} className="rounded-xl bg-slate-50 p-3">
                      <p className="text-xs capitalize text-slate-500">{key.replaceAll('_', ' ')}</p>
                      <p className="text-lg font-bold text-slate-900">{value}</p>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            <Card>
              <h2 className="mb-3 text-lg font-bold text-slate-900">Invite students or counsellors</h2>
              {createdCode && <div className="mb-3"><Alert type="success">One-time code: <strong>{createdCode}</strong></Alert></div>}
              <form onSubmit={submitInvite} className="flex flex-wrap items-end gap-3">
                <Field label="Email">
                  <input type="email" className={inputClass} value={invite.email} onChange={(e) => setInvite({ ...invite, email: e.target.value })} required />
                </Field>
                <Field label="Role">
                  <select className={inputClass} value={invite.membership_role} onChange={(e) => setInvite({ ...invite, membership_role: e.target.value })}>
                    <option value="student">Student</option>
                    <option value="counsellor">Counsellor</option>
                  </select>
                </Field>
                <Button type="submit">Create invitation</Button>
              </form>
              <div className="mt-4 space-y-2">
                {workspace.invitations.map((item) => (
                  <div key={item.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-100 px-3 py-2 text-sm">
                    <span>{item.email} · {item.membership_role} · <span className="text-slate-500">{item.status}</span></span>
                    {item.status === 'active' && (
                      <Button variant="ghost" onClick={() => run(async () => { await revokeInvitation(item.id); await loadWorkspace() }, 'Invitation revoked.')}>Revoke</Button>
                    )}
                  </div>
                ))}
              </div>
            </Card>

            <Card>
              <h2 className="mb-3 text-lg font-bold text-slate-900">Members</h2>
              <div className="space-y-2">
                {workspace.members.map((member) => (
                  <div key={member.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-100 px-3 py-2 text-sm">
                    <span>{member.full_name} · {member.email} · {member.membership_role}</span>
                    <span className="flex items-center gap-2">
                      <span className="text-xs text-slate-500">{member.school_consent ? 'Consent active' : member.membership_role === 'student' ? 'No consent' : '—'}</span>
                      {member.membership_role === 'counsellor' && (
                        <Button
                          variant="ghost"
                          onClick={() => run(async () => {
                            await updateInstitutionMember(member.id, member.status === 'active' ? 'inactive' : 'active')
                            await loadWorkspace()
                          }, 'Membership updated.')}
                        >
                          {member.status === 'active' ? 'Deactivate' : 'Reactivate'}
                        </Button>
                      )}
                    </span>
                  </div>
                ))}
              </div>
            </Card>

            <Card>
              <h2 className="mb-3 text-lg font-bold text-slate-900">Privacy requests</h2>
              {workspace.privacyRequests.length === 0 && <p className="text-sm text-slate-500">No requests for this school.</p>}
              {workspace.privacyRequests.map((item) => (
                <div key={item.id} className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 py-2 text-sm last:border-0">
                  <span>{item.user_email} · {item.request_type} · {item.status}</span>
                  <select
                    className={inputClass + ' max-w-[180px] py-1.5 text-xs'}
                    defaultValue={item.status}
                    onChange={(e) => run(async () => {
                      await reviewPrivacyRequest(item.id, { status: e.target.value, resolution: 'Reviewed by school administrator.' })
                      await loadWorkspace()
                    }, 'Privacy request updated.')}
                  >
                    <option value="pending">Pending</option>
                    <option value="in_progress">In progress</option>
                    <option value="completed">Completed</option>
                    <option value="rejected">Rejected</option>
                  </select>
                </div>
              ))}
            </Card>

            <Card>
              <h2 className="mb-3 text-lg font-bold text-slate-900">Recent activity</h2>
              {workspace.activity.slice(0, 10).map((item) => (
                <p key={item.id} className="border-b border-slate-100 py-2 text-xs text-slate-600 last:border-0">
                  {item.created_at} · {item.action}
                </p>
              ))}
            </Card>
          </div>
        )
      )}
    </div>
  )
}
