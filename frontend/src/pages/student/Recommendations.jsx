import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Bookmark, Check, RefreshCw, Sparkles, ThumbsUp } from 'lucide-react'
import Alert from '../../components/ui/Alert'
import Button from '../../components/ui/Button'
import Card from '../../components/ui/Card'
import PageHeader from '../../components/ui/PageHeader'
import Spinner from '../../components/ui/Spinner'
import { getSummary } from '../../api/student'
import {
  generateRecommendations,
  getModelStatus,
  getRecommendations,
  submitRecommendationFeedback,
  toggleRecommendationSaved,
} from '../../api/recommendations'
import { canSubmitFeedback } from '../../utils/feedback'
import { explanationSummary, formatScoreBreakdown } from '../../utils/guidance'

const COLORS = ['#4f5ce0', '#7ce3b5', '#b3c0ff']

function modelDatasetText(dataset) {
  if (!dataset) return 'Run python -m scripts.train_model to enable ML'
  if (typeof dataset === 'string') return dataset
  if (dataset.description) return dataset.description
  const parts = [dataset.rows && `${dataset.rows} rows`, dataset.classes && `${dataset.classes} classes`, dataset.features && `${dataset.features} features`].filter(Boolean)
  return parts.length ? `Curated synthetic dataset: ${parts.join(' · ')}` : 'Curated synthetic dataset'
}

function ScoreChart({ record }) {
  const data = [
    { name: 'Compatibility', score: record.compatibility_score },
    { name: 'Rule score', score: record.rule_score ?? 0 },
  ]
  if (record.ml_score !== null && record.ml_score !== undefined) {
    data.push({ name: 'ML score', score: record.ml_score })
  }
  return (
    <div className="h-36 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, left: -24, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="name" tick={{ fontSize: 11 }} />
          <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
          <Tooltip formatter={(value) => `${value} / 100`} />
          <Bar dataKey="score" radius={[6, 6, 0, 0]}>
            {data.map((entry, index) => <Cell key={entry.name} fill={COLORS[index % COLORS.length]} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

function ScoreBreakdown({ record }) {
  const rows = formatScoreBreakdown(record)
  if (rows.length === 0) {
    return <p className="mt-3 text-xs text-slate-400">Detailed score components are not available for earlier recommendations.</p>
  }
  const breakdown = record.score_breakdown
  return (
    <div className="mt-3 rounded-xl bg-slate-50 p-3">
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs font-bold uppercase tracking-wide text-slate-500">Score breakdown</p>
        <span className="text-[10px] font-semibold uppercase text-ink-500">{breakdown.scoring_mode === 'hybrid' ? 'Rules + ML' : 'Rules only'}</span>
      </div>
      <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1">
        {rows.map((row) => (
          <div key={row.key} className="flex justify-between gap-2 text-xs text-slate-600">
            <dt>{row.label}</dt>
            <dd className="font-semibold text-slate-800">{row.value}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-2 text-[11px] text-slate-500">
        Rule contribution {breakdown.rule_contribution} · ML contribution {breakdown.ml_contribution}
      </p>
    </div>
  )
}

function ExplanationInputs({ record }) {
  const summary = explanationSummary(record)
  if (!summary) return null
  return (
    <div className="mt-3 rounded-xl border border-slate-100 p-3">
      <p className="text-xs font-bold uppercase tracking-wide text-slate-500">What informed this score</p>
      <p className="mt-1 text-xs text-slate-600">
        {summary.used.length ? `Used: ${summary.used.join(', ')}.` : 'No profile signals were available beyond the catalogue.'}
      </p>
      {summary.missing.length > 0 && (
        <p className="mt-1 text-xs text-slate-500">Not supplied: {summary.missing.join(', ')}.</p>
      )}
      <p className="mt-1 text-[11px] text-slate-400">{summary.note}</p>
    </div>
  )
}

function FeedbackForm({ record, onSubmit }) {
  const [useful, setUseful] = useState('yes')
  const [rating, setRating] = useState('')
  const [comment, setComment] = useState('')
  const [consent, setConsent] = useState(false)
  const [sent, setSent] = useState(false)
  const [error, setError] = useState('')

  const submit = async (event) => {
    event.preventDefault()
    setError('')
    if (!canSubmitFeedback(consent)) {
      setError('Please tick the consent box before submitting feedback.')
      return
    }
    try {
      await onSubmit(record.id, {
        was_useful: useful === 'yes',
        rating: rating === '' ? null : Number(rating),
        comment: comment.trim(),
        consent_given: consent,
      })
      setSent(true)
    } catch (err) {
      setError(err.normalizedMessage)
    }
  }

  if (sent) {
    return (
      <div className="mt-3">
        <Alert type="success">Feedback recorded. Thank you.</Alert>
      </div>
    )
  }

  return (
    <form className="mt-4 rounded-xl bg-slate-50 p-4" onSubmit={submit}>
      <p className="text-xs font-bold uppercase tracking-wide text-slate-500">Optional feedback</p>
      <div className="mt-3 flex flex-wrap gap-3">
        <select value={useful} onChange={(event) => setUseful(event.target.value)} className="rounded-lg border border-slate-200 px-3 py-2 text-xs" aria-label="Was this useful?">
          <option value="yes">Useful</option>
          <option value="no">Not useful</option>
        </select>
        <select value={rating} onChange={(event) => setRating(event.target.value)} className="rounded-lg border border-slate-200 px-3 py-2 text-xs" aria-label="Rating">
          <option value="">No rating</option>
          {[1, 2, 3, 4, 5].map((value) => <option key={value} value={value}>{value} / 5</option>)}
        </select>
        <input
          value={comment}
          onChange={(event) => setComment(event.target.value)}
          placeholder="Short comment"
          maxLength={1000}
          aria-label="Short comment"
          className="min-w-[200px] flex-1 rounded-lg border border-slate-200 px-3 py-2 text-xs"
        />
      </div>
      <label className="mt-3 flex items-start gap-2 text-xs text-slate-600">
        <input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} className="mt-0.5" />
        I consent to storing this feedback for future review. Feedback does not automatically retrain the model.
      </label>
      <p className="mt-1 text-[11px] text-slate-400">Submission is enabled after you tick the consent box.</p>
      <Button type="submit" variant="secondary" disabled={!canSubmitFeedback(consent)} className="mt-3 px-3 py-1.5 text-xs"><ThumbsUp size={14} /> Submit feedback</Button>
      {error && <div className="mt-2"><Alert type="error">{error}</Alert></div>}
    </form>
  )
}

export default function Recommendations() {
  const [records, setRecords] = useState([])
  const [status, setStatus] = useState(null)
  const [onboarding, setOnboarding] = useState(null)
  const [meta, setMeta] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    getRecommendations().then(setRecords).catch((err) => setError(err.normalizedMessage))
    getModelStatus().then(setStatus).catch(() => setStatus(null))
    getSummary().then((data) => setOnboarding(data.onboarding_completed)).catch(() => setOnboarding(null))
  }, [])

  const generate = async () => {
    setBusy(true)
    setError('')
    try {
      const data = await generateRecommendations(6)
      setRecords(data.recommendations)
      setMeta(data)
    } catch (err) {
      setError(err.normalizedMessage)
    } finally {
      setBusy(false)
    }
  }

  const toggleSave = async (record) => {
    try {
      const updated = await toggleRecommendationSaved(record.id, !record.is_saved)
      setRecords((items) => items.map((item) => (item.id === record.id ? updated : item)))
    } catch (err) {
      setError(err.normalizedMessage)
    }
  }

  return (
    <div>
      <PageHeader
        title="Career recommendations"
        subtitle="Ranked using transparent rules and, when available, a calibrated model trained on curated synthetic profiles. Scores are guidance, not guarantees."
        actions={<Button onClick={generate} disabled={busy || onboarding === false}><RefreshCw size={16} className={busy ? 'animate-spin' : ''} /> {records.length ? 'Regenerate' : 'Generate recommendations'}</Button>}
      />

      {onboarding === false && (
        <Alert type="info">
          Complete your <Link className="font-semibold underline" to="/student/questionnaire">questionnaire</Link> before generating recommendations.
        </Alert>
      )}
      {error && <div className="mt-4"><Alert type="error">{error}</Alert></div>}

      <Card className="mt-4 bg-gradient-to-r from-ink-600 to-ink-800 text-white">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Sparkles size={22} />
            <div>
              <p className="font-semibold">Model status: {status?.available ? 'Available' : 'Not loaded'}</p>
              <p className="text-xs text-ink-100">
                {status?.selected_model || 'Rules-only mode'} · {modelDatasetText(status?.dataset)}
              </p>
            </div>
          </div>
          {meta && (
            <p className="text-xs text-ink-100">
              Scoring weights when ML applies: rules {Math.round(meta.weights.rules * 100)}% · ML {Math.round(meta.weights.ml * 100)}%
            </p>
          )}
        </div>
      </Card>

      {records.length === 0 ? (
        <Card className="mt-6 text-center">
          <p className="text-sm text-slate-600">No recommendations yet. Generate a shortlist to see explanations, scores and next steps.</p>
        </Card>
      ) : (
        <div className="mt-6 space-y-6">
          {records.map((record, index) => (
            <Card key={record.id}>
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <div className="flex items-center gap-3">
                    <span className="grid h-9 w-9 place-items-center rounded-xl bg-ink-50 text-sm font-bold text-ink-700">{index + 1}</span>
                    <div>
                      <h2 className="text-lg font-bold text-slate-900">{record.career?.name}</h2>
                      <p className="text-xs text-slate-500">{record.career?.category} · {record.career?.education_pathway}</p>
                    </div>
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <div className="text-right">
                    <p className="text-2xl font-bold text-ink-600">{record.compatibility_score}</p>
                    <p className="text-[11px] uppercase tracking-wide text-slate-400">compatibility / 100</p>
                  </div>
                  <Button
                    variant={record.is_saved ? 'mint' : 'secondary'}
                    onClick={() => toggleSave(record)}
                    aria-label={record.is_saved ? 'Remove from saved' : 'Save recommendation'}
                  >
                    {record.is_saved ? <Check size={16} /> : <Bookmark size={16} />}
                  </Button>
                </div>
              </div>

              <div className="mt-4 grid gap-6 lg:grid-cols-[320px_1fr]">
                <div>
                  <ScoreChart record={record} />
                  <ScoreBreakdown record={record} />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-slate-900">Why this fits</h3>
                  <ul className="mt-2 space-y-1.5">
                    {record.match_reasons?.map((reason, position) => (
                      <li key={position} className="flex gap-2 text-sm text-slate-600">
                        <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-mint-500" />{reason}
                      </li>
                    ))}
                  </ul>
                  <ExplanationInputs record={record} />
                  <div className="mt-4 grid gap-4 sm:grid-cols-2">
                    <div>
                      <p className="text-xs font-bold uppercase tracking-wide text-slate-400">Skills needed</p>
                      <p className="mt-1 text-sm text-slate-600">{record.skills_needed?.join(', ') || '—'}</p>
                    </div>
                    <div>
                      <p className="text-xs font-bold uppercase tracking-wide text-slate-400">Indicative qualifications</p>
                      <p className="mt-1 text-sm text-slate-600">{record.required_qualifications?.join(' · ') || '—'}</p>
                    </div>
                  </div>
                  {record.ml_probability !== null && record.ml_probability !== undefined && (
                    <p className="mt-3 text-xs text-slate-500">
                      Calibrated model probability: {(record.ml_probability * 100).toFixed(1)}% within the curated training distribution. This is separate from the compatibility score.
                    </p>
                  )}
                </div>
              </div>

              {record.alternative_careers?.length > 0 && (
                <p className="mt-4 text-xs text-slate-500">
                  Alternatives: {record.alternative_careers.map((item) => `${item.name} (${item.compatibility_score})`).join(', ')}
                </p>
              )}

              <div className="mt-4 flex flex-wrap gap-2">
                <Button variant="secondary" to={`/student/skill-gap?career=${record.career?.slug}`}>Analyse skills</Button>
                <Button variant="ghost" to={`/student/roadmaps?career=${record.career?.slug}`}>Generate roadmap</Button>
              </div>

              <FeedbackForm record={record} onSubmit={submitRecommendationFeedback} />
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
