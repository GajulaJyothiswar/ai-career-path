import { useCallback, useEffect, useState } from 'react'
import Alert from '../../components/ui/Alert'
import Button from '../../components/ui/Button'
import Card from '../../components/ui/Card'
import Field, { inputClass } from '../../components/ui/Field'
import PageHeader from '../../components/ui/PageHeader'
import { getActiveTenant, getTenants, leaveSchool } from '../../api/tenants'
import {
  createPrivacyRequest,
  getMyConsents,
  getMyPrivacyRequests,
  grantSchoolConsent,
  withdrawSchoolConsent,
} from '../../api/onboarding'
import { useAuth } from '../../context/AuthContext'
import { buildSchoolConsentPayload, privacyRequestLabel } from '../../utils/onboarding'

function message(error) {
  return error?.normalizedMessage || error?.response?.data?.error?.message || 'Something went wrong.'
}

export default function SchoolConsent() {
  const { refresh } = useAuth()
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [tenants, setTenants] = useState([])
  const [active, setActive] = useState(null)
  const [consents, setConsents] = useState([])
  const [requests, setRequests] = useState([])
  const [form, setForm] = useState({
    school_participation: true,
    data_sharing: true,
    counsellor_access: false,
    guardian_required: false,
    guardian_name: '',
    guardian_relationship: '',
    guardian_email: '',
    guardian_consent: false,
  })
  const [privacyType, setPrivacyType] = useState('access')
  const [privacyDetails, setPrivacyDetails] = useState('')

  const load = useCallback(async () => {
    const [tenantList, activeTenant, consentList, requestList] = await Promise.all([
      getTenants(),
      getActiveTenant(),
      getMyConsents(),
      getMyPrivacyRequests(),
    ])
    setTenants(tenantList.institutions || [])
    setActive(activeTenant.active_institution)
    setConsents(consentList)
    setRequests(requestList)
  }, [])

  useEffect(() => {
    load().catch((err) => setError(message(err)))
  }, [load])

  const run = async (action, successMessage) => {
    setError('')
    setNotice('')
    try {
      await action()
      if (successMessage) setNotice(successMessage)
      await load()
      await refresh()
    } catch (err) {
      setError(message(err))
    }
  }

  const submitConsent = (event) => {
    event.preventDefault()
    const institutionId = active?.id || tenants[0]?.id
    if (!institutionId) {
      setError('Join a school through an invitation before granting school consent.')
      return
    }
    run(
      () => grantSchoolConsent(buildSchoolConsentPayload(institutionId, form)),
      'School consent saved.',
    )
  }

  return (
    <div>
      <PageHeader
        title="School & consent"
        subtitle="Control which school can see your progress, and exercise your privacy rights at any time."
      />
      {error && <div className="mb-4"><Alert type="error">{error}</Alert></div>}
      {notice && <div className="mb-4"><Alert type="success">{notice}</Alert></div>}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-3 text-lg font-bold text-slate-900">Participation consent</h2>
          <p className="mb-4 text-sm text-slate-600">
            Active school: <strong>{active?.name || 'None'}</strong>. Your own profile and progress remain yours even if you withdraw.
          </p>
          <form onSubmit={submitConsent} className="space-y-3">
            {[
              ['school_participation', 'I consent to participate in this school workspace'],
              ['data_sharing', 'I consent to limited progress data sharing with this school'],
              ['counsellor_access', 'Allow assigned counsellors to view my profile'],
              ['guardian_required', 'Guardian consent is required'],
              ['guardian_consent', 'Guardian has consented'],
            ].map(([key, label]) => (
              <label key={key} className="flex items-start gap-2 text-sm text-slate-700">
                <input
                  type="checkbox"
                  className="mt-0.5"
                  checked={form[key]}
                  onChange={(e) => setForm({ ...form, [key]: e.target.checked })}
                />
                {label}
              </label>
            ))}
            <div className="grid gap-3 sm:grid-cols-3">
              <Field label="Guardian name">
                <input className={inputClass} value={form.guardian_name} onChange={(e) => setForm({ ...form, guardian_name: e.target.value })} />
              </Field>
              <Field label="Relationship">
                <input className={inputClass} value={form.guardian_relationship} onChange={(e) => setForm({ ...form, guardian_relationship: e.target.value })} />
              </Field>
              <Field label="Guardian email">
                <input type="email" className={inputClass} value={form.guardian_email} onChange={(e) => setForm({ ...form, guardian_email: e.target.value })} />
              </Field>
            </div>
            <Button type="submit">Save consent</Button>
          </form>

          <div className="mt-5 space-y-2 border-t border-slate-100 pt-4">
            {consents.map((item) => (
              <div key={item.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-slate-50 px-3 py-2 text-xs">
                <span>School #{item.institution_id} · {item.is_active ? 'Active' : item.withdrawn_at ? 'Withdrawn' : 'Incomplete'}</span>
                {item.is_active && (
                  <Button variant="ghost" onClick={() => run(() => withdrawSchoolConsent(item.id), 'Consent withdrawn.')}>
                    Withdraw
                  </Button>
                )}
              </div>
            ))}
            {consents.length === 0 && <p className="text-sm text-slate-500">No school consent records yet.</p>}
          </div>

          {active && (
            <div className="mt-5 border-t border-slate-100 pt-4">
              <Button variant="secondary" onClick={() => run(() => leaveSchool(), 'You left the school. Your account and progress were retained.')}>
                Leave school
              </Button>
            </div>
          )}
        </Card>

        <div className="space-y-6">
          <Card>
            <h2 className="mb-3 text-lg font-bold text-slate-900">Privacy request</h2>
            <form onSubmit={(event) => {
              event.preventDefault()
              run(async () => {
                await createPrivacyRequest({
                  request_type: privacyType,
                  details: privacyDetails || undefined,
                  institution_id: active?.id || undefined,
                })
                setPrivacyDetails('')
              }, 'Privacy request submitted.')
            }} className="space-y-3">
              <Field label="Request type">
                <select className={inputClass} value={privacyType} onChange={(e) => setPrivacyType(e.target.value)}>
                  <option value="access">Access my data</option>
                  <option value="correction">Correct my data</option>
                  <option value="withdraw_consent">Withdraw consent</option>
                  <option value="delete">Delete my data</option>
                </select>
              </Field>
              <Field label="Details" hint="Required for correction requests">
                <textarea className={inputClass} rows={3} value={privacyDetails} onChange={(e) => setPrivacyDetails(e.target.value)} />
              </Field>
              <Button type="submit">Submit request</Button>
            </form>
          </Card>

          <Card>
            <h2 className="mb-3 text-lg font-bold text-slate-900">My requests</h2>
            {requests.length === 0 && <p className="text-sm text-slate-500">No privacy requests submitted.</p>}
            {requests.map((item) => (
              <div key={item.id} className="border-b border-slate-100 py-2 text-sm last:border-0">
                <span className="font-semibold">{privacyRequestLabel(item.request_type)}</span>
                <span className="ml-2 text-xs text-slate-500">{item.status}</span>
                {item.resolution && <p className="text-xs text-slate-600">{item.resolution}</p>}
              </div>
            ))}
          </Card>
        </div>
      </div>
    </div>
  )
}
