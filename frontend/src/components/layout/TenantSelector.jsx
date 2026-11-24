import { useEffect, useState } from 'react'
import { School } from 'lucide-react'
import { getTenants, setActiveTenant } from '../../api/tenants'
import { useAuth } from '../../context/AuthContext'
import { inputClass } from '../ui/Field'

export default function TenantSelector() {
  const { refresh } = useAuth()
  const [institutions, setInstitutions] = useState([])
  const [activeId, setActiveId] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let mounted = true
    getTenants()
      .then((data) => {
        if (!mounted) return
        setInstitutions(data.institutions || [])
        setActiveId(data.active_institution_id == null ? '' : String(data.active_institution_id))
      })
      .catch(() => {
        if (mounted) setInstitutions([])
      })
    return () => {
      mounted = false
    }
  }, [])

  const change = async (event) => {
    const institutionId = event.target.value
    setBusy(true)
    setError('')
    try {
      await setActiveTenant(Number(institutionId))
      setActiveId(institutionId)
      await refresh()
    } catch (err) {
      setError(err.normalizedMessage || 'Unable to change the active school.')
    } finally {
      setBusy(false)
    }
  }

  if (institutions.length === 0) return null

  return (
    <div className="hidden items-center gap-2 sm:flex" title="Active school">
      <School size={16} className="text-slate-400" />
      <select
        aria-label="Active school"
        className={`${inputClass} w-48 py-1.5 text-xs`}
        value={activeId}
        disabled={busy}
        onChange={change}
      >
        <option value="">No school selected</option>
        {institutions.map((institution) => (
          <option key={institution.id} value={institution.id}>
            {institution.name}
          </option>
        ))}
      </select>
      {error && <span className="text-xs font-medium text-rose-600">{error}</span>}
    </div>
  )
}
