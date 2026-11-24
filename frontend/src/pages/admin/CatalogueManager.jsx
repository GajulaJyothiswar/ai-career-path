import { useEffect, useState } from 'react'
import Alert from '../../components/ui/Alert'
import Button from '../../components/ui/Button'
import Card from '../../components/ui/Card'
import Field, { inputClass } from '../../components/ui/Field'
import {
  createAdminCareer,
  createAdminCourse,
  createAdminPathway,
  createAdminResource,
  createAdminSkill,
  deleteAdminCareer,
  deleteAdminCourse,
  deleteAdminPathway,
  deleteAdminResource,
  deleteAdminSkill,
  getCatalogueOptions,
  getRequiredSkills,
  saveRequiredSkills,
  updateAdminCareer,
  updateAdminCourse,
  updateAdminPathway,
  updateAdminResource,
  updateAdminSkill,
} from '../../api/admin'

const SECTIONS = [
  { id: 'careers', label: 'Careers' },
  { id: 'pathways', label: 'Pathways' },
  { id: 'courses', label: 'Courses' },
  { id: 'skills', label: 'Skills' },
  { id: 'resources', label: 'Resources' },
]

const STATUS_OPTIONS = [
  { value: 'indicative', label: 'Indicative' },
  { value: 'verified', label: 'Verified' },
]

const IMPORTANCE_OPTIONS = [
  { value: 'core', label: 'Core' },
  { value: 'important', label: 'Important' },
  { value: 'helpful', label: 'Helpful' },
]

const SOURCE_FIELDS = [
  { key: 'source_name', label: 'Source name' },
  { key: 'source_url', label: 'Source URL (http/https)', type: 'url' },
  { key: 'last_verified_date', label: 'Last verified date', type: 'date' },
  { key: 'applicable_conditions', label: 'Applicable conditions', type: 'textarea' },
]

const GENERIC_SECTIONS = {
  pathways: {
    label: 'career pathway',
    listKey: 'pathways',
    nameKey: 'name',
    fields: [
      { key: 'name', label: 'Name', required: true },
      { key: 'category', label: 'Category', required: true },
      { key: 'description', label: 'Description', type: 'textarea' },
      { key: 'typical_duration', label: 'Typical duration' },
      { key: 'eligibility', label: 'Eligibility', type: 'textarea' },
      { key: 'state_applicability', label: 'State applicability (comma separated)', type: 'states' },
      { key: 'source_reference', label: 'Source reference' },
      ...SOURCE_FIELDS,
      { key: 'verification_status', label: 'Verification', type: 'select', options: STATUS_OPTIONS },
      { key: 'is_active', label: 'Active in catalogue', type: 'checkbox' },
    ],
    create: createAdminPathway,
    update: updateAdminPathway,
    remove: deleteAdminPathway,
  },
  courses: {
    label: 'course',
    listKey: 'courses',
    nameKey: 'name',
    fields: [
      { key: 'name', label: 'Name', required: true },
      { key: 'career_id', label: 'Career', type: 'select', optionsKey: 'careers', optionLabel: 'name', numeric: true, allowEmpty: true },
      { key: 'education_pathway_id', label: 'Pathway', type: 'select', optionsKey: 'pathways', optionLabel: 'name', numeric: true, allowEmpty: true },
      { key: 'category', label: 'Category' },
      { key: 'description', label: 'Description', type: 'textarea' },
      { key: 'eligibility', label: 'Eligibility', type: 'textarea' },
      { key: 'duration', label: 'Duration' },
      { key: 'state_applicability', label: 'State applicability (comma separated)', type: 'states' },
      { key: 'source_reference', label: 'Source reference' },
      ...SOURCE_FIELDS,
      { key: 'verification_status', label: 'Verification', type: 'select', options: STATUS_OPTIONS },
      { key: 'is_active', label: 'Active in catalogue', type: 'checkbox' },
    ],
    create: createAdminCourse,
    update: updateAdminCourse,
    remove: deleteAdminCourse,
  },
  skills: {
    label: 'skill',
    listKey: 'skills',
    nameKey: 'name',
    fields: [
      { key: 'name', label: 'Name', required: true },
      { key: 'category', label: 'Category' },
      { key: 'description', label: 'Description', type: 'textarea' },
    ],
    create: createAdminSkill,
    update: updateAdminSkill,
    remove: deleteAdminSkill,
  },
  resources: {
    label: 'learning resource',
    listKey: 'resources',
    nameKey: 'title',
    fields: [
      { key: 'title', label: 'Title', required: true },
      { key: 'provider', label: 'Provider' },
      { key: 'url', label: 'URL' },
      { key: 'resource_type', label: 'Resource type' },
      { key: 'skill_id', label: 'Skill', type: 'select', optionsKey: 'skills', optionLabel: 'name', numeric: true, allowEmpty: true },
      { key: 'career_id', label: 'Career', type: 'select', optionsKey: 'careers', optionLabel: 'name', numeric: true, allowEmpty: true },
      { key: 'duration_hours', label: 'Duration (hours)', type: 'number' },
      { key: 'cost_type', label: 'Cost type' },
      { key: 'language', label: 'Language' },
      { key: 'source_reference', label: 'Source reference' },
      ...SOURCE_FIELDS,
      { key: 'verification_status', label: 'Verification', type: 'select', options: STATUS_OPTIONS },
      { key: 'is_active', label: 'Active', type: 'checkbox' },
    ],
    create: createAdminResource,
    update: updateAdminResource,
    remove: deleteAdminResource,
  },
}

function emptyDraft(fields) {
  return fields.reduce((draft, field) => {
    draft[field.key] = field.type === 'checkbox' ? true : field.type === 'states' ? 'All India' : field.type === 'select' ? field.options?.[0]?.value ?? '' : ''
    return draft
  }, {})
}

function draftFromItem(item, fields) {
  return fields.reduce((draft, field) => {
    const value = item[field.key]
    draft[field.key] = field.type === 'states' || field.type === 'list'
      ? (Array.isArray(value) ? value.join(', ') : '')
      : value ?? ''
    return draft
  }, {})
}

function payloadFromDraft(draft, fields) {
  return fields.reduce((payload, field) => {
    if (!(field.key in draft)) return payload
    if (field.type === 'checkbox') {
      payload[field.key] = Boolean(draft[field.key])
    } else if (field.type === 'states' || field.type === 'list') {
      payload[field.key] = String(draft[field.key] || '')
        .split(/[,\n|]/)
        .map((part) => part.trim())
        .filter(Boolean)
    } else if (field.type === 'number') {
      payload[field.key] = draft[field.key] === '' ? null : Number(draft[field.key])
    } else if (field.numeric) {
      payload[field.key] = draft[field.key] === '' ? null : Number(draft[field.key])
    } else {
      payload[field.key] = draft[field.key]
    }
    return payload
  }, {})
}

function FieldControl({ field, value, options, onChange }) {
  const selectOptions = field.options || (options[field.optionsKey] || []).map((item) => ({
    value: item.id,
    label: item[field.optionLabel] || `Item ${item.id}`,
  }))

  if (field.type === 'checkbox') {
    return (
      <label className="flex items-center gap-2 text-sm text-slate-600">
        <input type="checkbox" checked={Boolean(value)} onChange={(event) => onChange(event.target.checked)} />
        {field.label}
      </label>
    )
  }

  if (field.type === 'textarea') {
    return (
      <Field label={field.label} htmlFor={`catalogue-${field.key}`}>
        <textarea
          id={`catalogue-${field.key}`}
          className={inputClass}
          rows={3}
          value={value ?? ''}
          onChange={(event) => onChange(event.target.value)}
          required={field.required}
        />
      </Field>
    )
  }

  if (field.type === 'select') {
    return (
      <Field label={field.label} htmlFor={`catalogue-${field.key}`}>
        <select
          id={`catalogue-${field.key}`}
          className={inputClass}
          value={value ?? ''}
          onChange={(event) => onChange(event.target.value)}
        >
          {field.allowEmpty && <option value="">None</option>}
          {selectOptions.map((option) => (
            <option key={option.value} value={option.value}>{option.label}</option>
          ))}
        </select>
      </Field>
    )
  }

  return (
    <Field label={field.label} htmlFor={`catalogue-${field.key}`}>
      <input
        id={`catalogue-${field.key}`}
        className={inputClass}
        type={field.type === 'number' ? 'number' : field.type === 'date' ? 'date' : field.type === 'url' ? 'url' : 'text'}
        min={field.type === 'number' ? 0 : undefined}
        value={value ?? ''}
        onChange={(event) => onChange(event.target.value)}
        required={field.required}
      />
    </Field>
  )
}

function GenericCatalogue({ sectionId, options, onMessage, onError, onChanged }) {
  const config = GENERIC_SECTIONS[sectionId]
  const items = options[config.listKey] || []
  const [selectedId, setSelectedId] = useState('')
  const [draft, setDraft] = useState(() => emptyDraft(config.fields))
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    setSelectedId('')
    setDraft(emptyDraft(config.fields))
  }, [sectionId, config])

  const selectItem = (item) => {
    setSelectedId(item.id)
    setDraft(draftFromItem(item, config.fields))
  }

  const save = async (event) => {
    event.preventDefault()
    setBusy(true)
    try {
      const payload = payloadFromDraft(draft, config.fields)
      const data = selectedId
        ? await config.update(selectedId, payload)
        : await config.create(payload)
      onMessage(data.message || `${config.label} saved.`)
      setSelectedId(data[sectionId === 'resources' ? 'resource' : sectionId.slice(0, -1)]?.id || selectedId)
      await onChanged()
    } catch (err) {
      onError(err.normalizedMessage || `Could not save ${config.label}.`)
    } finally {
      setBusy(false)
    }
  }

  const remove = async (item) => {
    if (!window.confirm(`Delete ${item[config.nameKey]}? This cannot be undone.`)) return
    setBusy(true)
    try {
      const data = await config.remove(item.id)
      onMessage(data.message || `${config.label} deleted.`)
      if (selectedId === item.id) {
        setSelectedId('')
        setDraft(emptyDraft(config.fields))
      }
      await onChanged()
    } catch (err) {
      onError(err.normalizedMessage || `Could not delete ${config.label}.`)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="grid gap-5 lg:grid-cols-[1fr_380px]">
      <Card>
        <div className="flex items-center justify-between gap-3">
          <h2 className="text-lg font-bold text-slate-900">Manage {sectionId}</h2>
          <Button variant="ghost" onClick={() => { setSelectedId(''); setDraft(emptyDraft(config.fields)) }}>
            New {config.label}
          </Button>
        </div>
        <div className="mt-4 max-h-[560px] space-y-2 overflow-y-auto pr-1">
          {items.map((item) => (
            <div key={item.id} className={`flex items-center justify-between gap-2 rounded-xl border p-3 ${selectedId === item.id ? 'border-ink-300 bg-ink-50' : 'border-slate-100'}`}>
              <button type="button" className="min-w-0 text-left" onClick={() => selectItem(item)}>
                <span className="block truncate text-sm font-semibold text-slate-800">{item[config.nameKey]}</span>
                <span className="block text-xs text-slate-500">
                  {item.source_label || item.verification_label || item.verification_status || 'Catalogue record'}
                  {item.freshness_label ? ` · ${item.freshness_label}` : ''}
                  {item.is_active === false ? ' · inactive' : ''}
                </span>
              </button>
              <Button variant="ghost" className="px-2 py-1 text-xs" disabled={busy} onClick={() => remove(item)}>Delete</Button>
            </div>
          ))}
          {items.length === 0 && <p className="text-sm text-slate-500">No records yet.</p>}
        </div>
      </Card>

      <Card>
        <h2 className="text-lg font-bold text-slate-900">{selectedId ? `Edit ${config.label}` : `Add ${config.label}`}</h2>
        <form className="mt-4 space-y-3" onSubmit={save}>
          {config.fields.map((field) => (
            <FieldControl
              key={field.key}
              field={field}
              value={draft[field.key]}
              options={options}
              onChange={(value) => setDraft((current) => ({ ...current, [field.key]: value }))}
            />
          ))}
          <Button type="submit" disabled={busy}>{busy ? 'Saving…' : 'Save record'}</Button>
        </form>
      </Card>
    </div>
  )
}

const CAREER_FIELDS = [
  { key: 'name', label: 'Name', required: true },
  { key: 'slug', label: 'Slug', required: true },
  { key: 'category', label: 'Category', required: true },
  { key: 'description', label: 'Description', type: 'textarea' },
  { key: 'eligibility', label: 'Eligibility information', type: 'textarea' },
  { key: 'related_interests', label: 'Related interests (comma separated, from questionnaire options)', type: 'list' },
  { key: 'related_strengths', label: 'Related strengths (comma separated, from questionnaire options)', type: 'list' },
  { key: 'career_opportunities', label: 'Career opportunities (comma separated)', type: 'list' },
  { key: 'duration', label: 'Duration' },
  { key: 'education_pathway_id', label: 'Pathway', type: 'select', optionsKey: 'pathways', optionLabel: 'name', numeric: true, allowEmpty: true },
  { key: 'state_applicability', label: 'State applicability (comma separated)', type: 'states' },
  { key: 'source_reference', label: 'Source reference' },
  ...SOURCE_FIELDS,
  { key: 'verification_status', label: 'Verification', type: 'select', options: STATUS_OPTIONS },
  { key: 'is_active', label: 'Active in catalogue', type: 'checkbox' },
]

function blankCareer() {
  return {
    ...emptyDraft(CAREER_FIELDS),
    state_applicability: 'All India',
    verification_status: 'indicative',
    is_active: true,
  }
}

function CareerCatalogue({ options, onMessage, onError, onChanged }) {
  const careers = options.careers || []
  const [selectedId, setSelectedId] = useState('')
  const [draft, setDraft] = useState(blankCareer)
  const [requiredSkills, setRequiredSkills] = useState([])
  const [skillRows, setSkillRows] = useState([])
  const [busy, setBusy] = useState(false)

  const loadRequiredSkills = async (careerId) => {
    if (!careerId) {
      setRequiredSkills([])
      setSkillRows([])
      return
    }
    try {
      const rows = await getRequiredSkills(careerId)
      setRequiredSkills(rows)
      setSkillRows(rows.map((row) => ({ ...row })))
    } catch (err) {
      onError(err.normalizedMessage || 'Could not load required skills.')
    }
  }

  useEffect(() => {
    if (selectedId) loadRequiredSkills(selectedId)
  }, [selectedId])

  const selectCareer = (career) => {
    setSelectedId(career.id)
    setDraft(draftFromItem(career, CAREER_FIELDS))
  }

  const saveCareer = async (event) => {
    event.preventDefault()
    setBusy(true)
    try {
      const payload = payloadFromDraft(draft, CAREER_FIELDS)
      const data = selectedId
        ? await updateAdminCareer(selectedId, payload)
        : await createAdminCareer(payload)
      onMessage(data.message || 'Career saved.')
      setSelectedId(data.career.id)
      await onChanged()
    } catch (err) {
      onError(err.normalizedMessage || 'Could not save career.')
    } finally {
      setBusy(false)
    }
  }

  const removeCareer = async (career) => {
    if (!window.confirm(`Delete ${career.name}? Careers with student history must be deactivated instead.`)) return
    setBusy(true)
    try {
      const data = await deleteAdminCareer(career.id)
      onMessage(data.message || 'Career deleted.')
      setSelectedId('')
      setDraft(blankCareer())
      await onChanged()
    } catch (err) {
      onError(err.normalizedMessage || 'Could not delete career.')
    } finally {
      setBusy(false)
    }
  }

  const updateRow = (index, key, value) => {
    setSkillRows((rows) => rows.map((row, rowIndex) => rowIndex === index ? { ...row, [key]: value } : row))
  }

  const saveSkills = async (event) => {
    event.preventDefault()
    if (!selectedId) {
      onError('Select or save a career before editing its required skills.')
      return
    }
    setBusy(true)
    try {
      const payload = skillRows.map((row) => {
        const item = { importance: row.importance || 'important', priority: Number(row.priority) || 5 }
        if (row.skill_id) item.skill_id = Number(row.skill_id)
        else item.name = row.name
        return item
      })
      const data = await saveRequiredSkills(selectedId, payload)
      onMessage(data.message || 'Required skills updated.')
      await loadRequiredSkills(selectedId)
      await onChanged()
    } catch (err) {
      onError(err.normalizedMessage || 'Could not save required skills.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="grid gap-5 lg:grid-cols-[1fr_420px]">
      <Card>
        <div className="flex items-center justify-between gap-3">
          <h2 className="text-lg font-bold text-slate-900">Careers</h2>
          <Button variant="ghost" onClick={() => { setSelectedId(''); setDraft(blankCareer()); setSkillRows([]) }}>
            New career
          </Button>
        </div>
        <div className="mt-4 max-h-[560px] space-y-2 overflow-y-auto pr-1">
          {careers.map((career) => (
            <div key={career.id} className={`flex items-center justify-between gap-2 rounded-xl border p-3 ${selectedId === career.id ? 'border-ink-300 bg-ink-50' : 'border-slate-100'}`}>
              <button type="button" className="min-w-0 text-left" onClick={() => selectCareer(career)}>
                <span className="block truncate text-sm font-semibold text-slate-800">{career.name}</span>
                <span className="block text-xs text-slate-500">
                  {career.source_label || career.verification_label || career.verification_status}
                  {career.freshness_label ? ` · ${career.freshness_label}` : ''}
                  {career.is_active === false ? ' · inactive' : ''}
                </span>
              </button>
              <Button variant="ghost" className="px-2 py-1 text-xs" disabled={busy} onClick={() => removeCareer(career)}>Delete</Button>
            </div>
          ))}
        </div>
      </Card>

      <div className="space-y-5">
        <Card>
          <h2 className="text-lg font-bold text-slate-900">{selectedId ? 'Edit career' : 'Add career'}</h2>
          <form className="mt-4 space-y-3" onSubmit={saveCareer}>
            {CAREER_FIELDS.map((field) => (
              <FieldControl
                key={field.key}
                field={field}
                value={draft[field.key]}
                options={options}
                onChange={(value) => setDraft((current) => ({ ...current, [field.key]: value }))}
              />
            ))}
            <Button type="submit" disabled={busy}>{busy ? 'Saving…' : 'Save career'}</Button>
          </form>
        </Card>

        <Card>
          <h2 className="text-lg font-bold text-slate-900">Required skills</h2>
          <p className="mt-1 text-xs text-slate-500">Core skills weigh more in skill-gap analysis. Save to replace the selected career's list.</p>
          <form className="mt-3 space-y-3" onSubmit={saveSkills}>
            {skillRows.map((row, index) => (
              <div key={`${row.skill_id || row.name}-${index}`} className="space-y-2 rounded-xl border border-slate-100 p-3">
                <select
                  className={inputClass}
                  value={row.skill_id || ''}
                  onChange={(event) => updateRow(index, 'skill_id', event.target.value)}
                >
                  <option value="">New skill (enter name below)</option>
                  {(options.skills || []).map((skill) => (
                    <option key={skill.id} value={skill.id}>{skill.name}</option>
                  ))}
                </select>
                {!row.skill_id && (
                  <input
                    className={inputClass}
                    placeholder="New skill name"
                    value={row.name || ''}
                    onChange={(event) => updateRow(index, 'name', event.target.value)}
                  />
                )}
                <div className="grid grid-cols-2 gap-2">
                  <select className={inputClass} value={row.importance} onChange={(event) => updateRow(index, 'importance', event.target.value)}>
                    {IMPORTANCE_OPTIONS.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
                  </select>
                  <input className={inputClass} type="number" min="1" value={row.priority || 5} onChange={(event) => updateRow(index, 'priority', event.target.value)} />
                </div>
                <Button variant="ghost" className="px-2 py-1 text-xs" onClick={() => setSkillRows((rows) => rows.filter((_, rowIndex) => rowIndex !== index))}>
                  Remove
                </Button>
              </div>
            ))}
            <div className="flex gap-2">
              <Button variant="ghost" onClick={() => setSkillRows((rows) => [...rows, { skill_id: '', name: '', importance: 'important', priority: rows.length + 1 }])}>
                Add skill
              </Button>
              <Button type="submit" disabled={busy || !selectedId}>Save required skills</Button>
            </div>
            {requiredSkills.length > 0 && (
              <p className="text-xs text-slate-500">{requiredSkills.length} required skill(s) currently saved.</p>
            )}
          </form>
        </Card>
      </div>
    </div>
  )
}

export default function CatalogueManager({ onMessage, onError, onChanged }) {
  const [section, setSection] = useState('careers')
  const [options, setOptions] = useState(null)
  const [localMessage, setLocalMessage] = useState('')
  const [localError, setLocalError] = useState('')

  const notifyMessage = (message) => {
    setLocalError('')
    setLocalMessage(message)
    if (onMessage) onMessage(message)
  }
  const notifyError = (message) => {
    setLocalMessage('')
    setLocalError(message)
    if (onError) onError(message)
  }

  const load = async () => {
    try {
      setOptions(await getCatalogueOptions())
      if (onChanged) await onChanged()
    } catch (err) {
      notifyError(err.normalizedMessage || 'Could not load catalogue options.')
    }
  }

  useEffect(() => { load() }, [])

  if (!options) return <p className="text-sm text-slate-500">Loading catalogue…</p>

  return (
    <div>
      {localMessage && <Alert type="success">{localMessage}</Alert>}
      {localError && <Alert type="error">{localError}</Alert>}
      <div className="mb-5 flex flex-wrap gap-2">
        {SECTIONS.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setSection(item.id)}
            className={`rounded-xl px-3 py-2 text-sm font-semibold ${section === item.id ? 'bg-ink-600 text-white' : 'border border-slate-200 bg-white text-slate-600'}`}
          >
            {item.label}
          </button>
        ))}
      </div>
      {section === 'careers' ? (
        <CareerCatalogue options={options} onMessage={notifyMessage} onError={notifyError} onChanged={load} />
      ) : (
        <GenericCatalogue
          key={section}
          sectionId={section}
          options={options}
          onMessage={notifyMessage}
          onError={notifyError}
          onChanged={load}
        />
      )}
    </div>
  )
}
