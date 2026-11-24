import { useEffect, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { ArrowLeft, ArrowRight, Check, Loader2, Sparkles } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import Button from '../../components/ui/Button'
import Card from '../../components/ui/Card'
import Alert from '../../components/ui/Alert'
import Field, { inputClass } from '../../components/ui/Field'
import ChipSelect from '../../components/ui/ChipSelect'
import Spinner from '../../components/ui/Spinner'
import { getOptions, getProfile, submitQuestionnaire } from '../../api/student'
import { useAuth } from '../../context/AuthContext'
import { isPercentage } from '../../utils/validation'

const steps = [
  { title: 'About you', subtitle: 'A few basics so we can tailor examples to your context.' },
  { title: 'Class 10 academics', subtitle: 'Only your total percentage is needed — no marksheet upload.' },
  { title: 'Your interests', subtitle: 'Optional — pick everything that genuinely excites you.' },
  { title: 'Your strengths', subtitle: 'Optional — what do people usually say you are good at?' },
  { title: 'Skills you already have', subtitle: 'Optional — be honest; we never assume a skill you have not told us about.' },
  { title: 'Learning preferences', subtitle: 'Optional — help us shape a roadmap that works for you.' },
]

const emptyForm = {
  age: '',
  state: '',
  district: '',
  preferred_language: 'English',
  tenth_percentage: '',
  education_board: '',
  school_type: '',
  preferred_subjects: [],
  preferred_stream: '',
  career_goals: [],
  marksheet_upload_consent: false,
  marksheet_note: '',
  interests: [],
  additional_interests: '',
  strengths: [],
  skills: [],
  learning_preference: '',
  higher_education_interest: '',
  preferred_study_duration: '',
  budget_preference: '',
  preferred_study_location: '',
  willing_to_relocate: '',
}

const selectClass = inputClass

export default function Questionnaire() {
  const navigate = useNavigate()
  const { user, refresh } = useAuth()
  const [step, setStep] = useState(0)
  const [options, setOptions] = useState(null)
  const [form, setForm] = useState(emptyForm)
  const [errors, setErrors] = useState({})
  const [saving, setSaving] = useState(false)
  const [loadError, setLoadError] = useState('')

  useEffect(() => {
    let active = true
    Promise.all([getOptions(), getProfile()])
      .then(([optionData, profile]) => {
        if (!active) return
        setOptions(optionData)
        setForm({
          ...emptyForm,
          age: profile.age ?? '',
          state: profile.state ?? '',
          district: profile.district ?? '',
          preferred_language: profile.preferred_language || 'English',
          tenth_percentage: profile.tenth_percentage ?? '',
          education_board: profile.education_board ?? '',
          school_type: profile.school_type ?? '',
          preferred_subjects: profile.preferred_subjects || [],
          preferred_stream: profile.preferred_stream ?? '',
          career_goals: profile.career_goals || [],
          marksheet_upload_consent: Boolean(profile.marksheet_upload_consent),
          marksheet_note: profile.marksheet_note ?? '',
          interests: profile.interests || [],
          additional_interests: profile.additional_interests ?? '',
          strengths: profile.strengths || [],
          skills: profile.skills || [],
          learning_preference: profile.learning_preference ?? '',
          higher_education_interest: profile.higher_education_interest ?? '',
          preferred_study_duration: profile.preferred_study_duration ?? '',
          budget_preference: profile.budget_preference ?? '',
          preferred_study_location: profile.preferred_study_location ?? '',
          willing_to_relocate: profile.willing_to_relocate == null ? '' : profile.willing_to_relocate ? 'Yes' : 'No',
        })
      })
      .catch((error) => active && setLoadError(error.normalizedMessage))
    return () => { active = false }
  }, [])

  const setField = (field, value) => {
    setForm((prev) => ({ ...prev, [field]: value }))
    setErrors((prev) => ({ ...prev, [field]: undefined }))
  }

  const validateStep = (index) => {
    const next = {}
    if (index === 0 && form.age !== '' && (Number(form.age) < 10 || Number(form.age) > 100)) {
      next.age = 'Age should be between 10 and 100.'
    }
    if (index === 1 && !isPercentage(form.tenth_percentage)) {
      next.tenth_percentage = 'Enter your total percentage (0-100).'
    }
    setErrors(next)
    return Object.keys(next).length === 0
  }

  const next = () => {
    if (validateStep(step)) setStep((value) => Math.min(value + 1, steps.length - 1))
  }

  const back = () => setStep((value) => Math.max(value - 1, 0))

  const submit = async () => {
    for (let index = 0; index < steps.length; index += 1) {
      if (!validateStep(index)) {
        setStep(index)
        return
      }
    }
    setSaving(true)
    try {
      await submitQuestionnaire(form)
      await refresh()
      navigate('/student/dashboard', { state: { message: 'Questionnaire complete. Explore your recommendations below.' } })
    } catch (error) {
      setErrors({ submit: error.normalizedMessage })
    } finally {
      setSaving(false)
    }
  }

  const completed = Math.round((step / (steps.length - 1)) * 100)

  if (!options) {
    return (
      <div className="mx-auto max-w-4xl">
        {loadError ? <Alert type="error">{loadError}</Alert> : <Spinner label="Loading questionnaire options…" />}
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-4xl">
      <div className="mb-6">
        <p className="text-xs font-bold uppercase tracking-widest text-ink-600">Student questionnaire</p>
        <h1 className="mt-1.5 text-2xl font-bold text-slate-900 sm:text-3xl">Let's build your profile</h1>
        <p className="mt-2 text-sm text-slate-600">
          Signed in as {user?.full_name}. You can revisit and change these answers any time.
        </p>
      </div>

      <div className="mb-6">
        <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
          <span>Step {step + 1} of {steps.length}</span>
          <span>{completed}% complete</span>
        </div>
        <div className="mt-2 flex gap-1.5">
          {steps.map((item, index) => (
            <button
              key={item.title}
              type="button"
              onClick={() => index < step && setStep(index)}
              disabled={index > step}
              aria-label={`Go to step ${index + 1}: ${item.title}`}
              className={`h-2 flex-1 rounded-full transition ${index <= step ? 'bg-ink-500' : 'bg-slate-200'} ${index < step ? 'cursor-pointer' : 'cursor-default'}`}
            />
          ))}
        </div>
      </div>

      <Card className="min-h-[380px]">
        {errors.submit && <div className="mb-4"><Alert type="error">{errors.submit}</Alert></div>}
        <AnimatePresence mode="wait">
          <motion.div
            key={step}
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -20 }}
            transition={{ duration: 0.22 }}
          >
            <div className="mb-6 flex items-start gap-3">
              <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-ink-50 text-ink-600"><Sparkles size={19} /></span>
              <div>
                <h2 className="text-xl font-bold text-slate-900">{steps[step].title}</h2>
                <p className="mt-1 text-sm text-slate-600">{steps[step].subtitle}</p>
              </div>
            </div>

            {step === 0 && (
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Full name" hint="Taken from your account.">
                  <input className={`${selectClass} bg-slate-50`} value={user?.full_name || ''} disabled />
                </Field>
                <Field label="Age" htmlFor="age" error={errors.age} hint="Optional">
                  <input id="age" type="number" min="10" max="100" className={selectClass} value={form.age} onChange={(e) => setField('age', e.target.value)} placeholder="e.g. 16" />
                </Field>
                <Field label="State / Union Territory" htmlFor="state">
                  <select id="state" className={selectClass} value={form.state} onChange={(e) => setField('state', e.target.value)}>
                    <option value="">Select your state</option>
                    {options.states.map((state) => <option key={state}>{state}</option>)}
                  </select>
                </Field>
                <Field label="District" htmlFor="district" hint="Optional">
                  <input id="district" className={selectClass} value={form.district} onChange={(e) => setField('district', e.target.value)} placeholder="e.g. Bengaluru" />
                </Field>
                <Field label="Preferred language" htmlFor="language">
                  <select id="language" className={selectClass} value={form.preferred_language} onChange={(e) => setField('preferred_language', e.target.value)}>
                    {options.languages.map((language) => <option key={language}>{language}</option>)}
                  </select>
                </Field>
              </div>
            )}

            {step === 1 && (
              <div className="space-y-5">
                <div className="grid gap-4 sm:grid-cols-2">
                  <Field label="Class 10 total percentage" htmlFor="percentage" error={errors.tenth_percentage} hint="The only required academic answer.">
                    <input id="percentage" type="number" step="0.01" min="0" max="100" className={selectClass} value={form.tenth_percentage} onChange={(e) => setField('tenth_percentage', e.target.value)} placeholder="e.g. 82.5" />
                  </Field>
                  <Field label="Education board" htmlFor="board" hint="Optional">
                    <select id="board" className={selectClass} value={form.education_board} onChange={(e) => setField('education_board', e.target.value)}>
                      <option value="">Select your board</option>
                      {options.boards.map((board) => <option key={board}>{board}</option>)}
                    </select>
                  </Field>
                  <Field label="School type" htmlFor="school" hint="Optional">
                    <select id="school" className={selectClass} value={form.school_type} onChange={(e) => setField('school_type', e.target.value)}>
                      <option value="">Prefer not to say</option>
                      {options.school_types.map((type) => <option key={type}>{type}</option>)}
                    </select>
                  </Field>
                  <Field label="Intended stream" htmlFor="stream" hint="Optional">
                    <select id="stream" className={selectClass} value={form.preferred_stream} onChange={(e) => setField('preferred_stream', e.target.value)}>
                      <option value="">Not sure yet</option>
                      {(options.streams || []).map((stream) => <option key={stream}>{stream}</option>)}
                    </select>
                  </Field>
                </div>

                <div>
                  <p className="mb-2 text-sm font-semibold text-slate-700">Subjects you enjoy <span className="font-normal text-slate-400">(optional)</span></p>
                  <ChipSelect label="Preferred subjects" options={options.subjects || []} selected={form.preferred_subjects} onChange={(value) => setField('preferred_subjects', value)} />
                </div>
                <div>
                  <p className="mb-2 text-sm font-semibold text-slate-700">What are you aiming for? <span className="font-normal text-slate-400">(optional)</span></p>
                  <ChipSelect label="Career goals" options={options.career_goals || []} selected={form.career_goals} onChange={(value) => setField('career_goals', value)} />
                </div>

                <div className="rounded-xl border border-slate-200 p-4">
                  <label className="flex items-start gap-2 text-sm text-slate-700">
                    <input type="checkbox" className="mt-0.5" checked={form.marksheet_upload_consent} onChange={(e) => setField('marksheet_upload_consent', e.target.checked)} />
                    <span>
                      I may want to provide marksheet details later.
                      <span className="mt-1 block text-xs text-slate-500">This records your preference only. No file is uploaded or stored in this phase, and your questionnaire still works if you leave it unticked.</span>
                    </span>
                  </label>
                  <div className="mt-3">
                    <Field label="Optional note about your academics" htmlFor="marksheet-note" hint="Do not enter full marks, roll numbers or document IDs.">
                      <input id="marksheet-note" className={selectClass} value={form.marksheet_note} onChange={(e) => setField('marksheet_note', e.target.value)} placeholder="e.g. Science stream with PCM" maxLength={500} />
                    </Field>
                  </div>
                </div>

                <div className="rounded-xl bg-ink-50 p-4 text-sm text-ink-800">
                  <strong>Board differences:</strong> syllabus, subject combinations and eligibility can differ by state and year.
                  Treat recommendations as indicative and verify details with your board or institution.
                </div>
              </div>
            )}

            {step === 2 && (
              <div className="space-y-4">
                <ChipSelect label="Interests" options={options.interests} selected={form.interests} onChange={(value) => setField('interests', value)} />
                {errors.interests && <p className="text-xs font-medium text-rose-600">{errors.interests}</p>}
                <Field label="Anything else you are interested in?" htmlFor="extra-interests" hint="Optional — write your own interest.">
                  <input id="extra-interests" className={selectClass} value={form.additional_interests} onChange={(e) => setField('additional_interests', e.target.value)} placeholder="e.g. Robotics, Music, Law" />
                </Field>
              </div>
            )}

            {step === 3 && (
              <div className="space-y-4">
                <ChipSelect label="Strengths" options={options.strengths} selected={form.strengths} onChange={(value) => setField('strengths', value)} />
                {errors.strengths && <p className="text-xs font-medium text-rose-600">{errors.strengths}</p>}
              </div>
            )}

            {step === 4 && (
              <div className="space-y-4">
                <ChipSelect label="Existing skills" options={options.skills} selected={form.skills} onChange={(value) => setField('skills', value)} />
                <Alert type="info">
                  Only the skills you select here are treated as existing skills. If you are starting fresh, leave this empty —
                  all career skills will then appear as missing skills to learn.
                </Alert>
              </div>
            )}

            {step === 5 && (
              <div className="space-y-5">
                <div>
                  <p className="mb-2 text-sm font-semibold text-slate-700">How do you prefer to learn?</p>
                  <div className="grid gap-3 sm:grid-cols-3">
                    {options.learning_preferences.map((item) => (
                      <button
                        key={item.value}
                        type="button"
                        onClick={() => setField('learning_preference', item.value)}
                        className={`rounded-xl border p-4 text-left transition ${form.learning_preference === item.value ? 'border-ink-500 bg-ink-50 ring-2 ring-ink-100' : 'border-slate-200 hover:border-ink-300'}`}
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-slate-900">{item.label}</span>
                          {form.learning_preference === item.value && <Check size={16} className="text-ink-600" />}
                        </div>
                        <p className="mt-1.5 text-xs leading-relaxed text-slate-600">{item.description}</p>
                      </button>
                    ))}
                  </div>
                  {errors.learning_preference && <p className="mt-2 text-xs font-medium text-rose-600">{errors.learning_preference}</p>}
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <Field label="Interested in higher education?" htmlFor="higher-ed">
                    <select id="higher-ed" className={selectClass} value={form.higher_education_interest} onChange={(e) => setField('higher_education_interest', e.target.value)}>
                      <option value="">Select</option>
                      {options.higher_education_interest.map((item) => <option key={item}>{item}</option>)}
                    </select>
                  </Field>
                  <Field label="Preferred study duration" htmlFor="duration">
                    <select id="duration" className={selectClass} value={form.preferred_study_duration} onChange={(e) => setField('preferred_study_duration', e.target.value)}>
                      <option value="">Select</option>
                      {options.study_durations.map((item) => <option key={item}>{item}</option>)}
                    </select>
                  </Field>
                  <Field label="Budget preference" htmlFor="budget" hint="Optional">
                    <select id="budget" className={selectClass} value={form.budget_preference} onChange={(e) => setField('budget_preference', e.target.value)}>
                      <option value="">Select</option>
                      {options.budget_preferences.map((item) => <option key={item}>{item}</option>)}
                    </select>
                  </Field>
                  <Field label="Preferred study location" htmlFor="location">
                    <select id="location" className={selectClass} value={form.preferred_study_location} onChange={(e) => setField('preferred_study_location', e.target.value)}>
                      <option value="">Select</option>
                      {options.study_locations.map((item) => <option key={item}>{item}</option>)}
                    </select>
                  </Field>
                  <Field label="Willing to relocate?" htmlFor="relocate">
                    <select id="relocate" className={selectClass} value={form.willing_to_relocate} onChange={(e) => setField('willing_to_relocate', e.target.value)}>
                      <option value="">Select</option>
                      {options.relocate_options.map((item) => <option key={item}>{item}</option>)}
                    </select>
                  </Field>
                </div>
              </div>
            )}
          </motion.div>
        </AnimatePresence>

        <div className="mt-8 flex items-center justify-between border-t border-slate-100 pt-5">
          <Button variant="secondary" onClick={back} disabled={step === 0 || saving}>
            <ArrowLeft size={16} /> Back
          </Button>
          {step < steps.length - 1 ? (
            <Button onClick={next}>
              Continue <ArrowRight size={16} />
            </Button>
          ) : (
            <Button onClick={submit} disabled={saving}>
              {saving ? <><Loader2 size={16} className="animate-spin" /> Saving…</> : <><Check size={16} /> Save & see recommendations</>}
            </Button>
          )}
        </div>
      </Card>
    </div>
  )
}
