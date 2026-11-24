import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { PolarAngleAxis, RadialBar, RadialBarChart, ResponsiveContainer } from 'recharts'
import { CheckCircle2, CircleAlert, ExternalLink, Target } from 'lucide-react'
import Alert from '../../components/ui/Alert'
import Button from '../../components/ui/Button'
import Card from '../../components/ui/Card'
import PageHeader from '../../components/ui/PageHeader'
import Spinner from '../../components/ui/Spinner'
import { getCareers } from '../../api/careers'
import { generateSkillGap } from '../../api/learning'

function SkillList({ items, tone }) {
  if (!items?.length) return <p className="text-sm text-slate-500">Nothing to list.</p>
  const Icon = tone === 'matching' ? CheckCircle2 : CircleAlert
  return (
    <ul className="space-y-2">
      {items.map((item) => (
        <li key={item.name} className="flex items-start gap-2 text-sm text-slate-700">
          <Icon size={16} className={`mt-0.5 shrink-0 ${tone === 'matching' ? 'text-mint-600' : 'text-amber-500'}`} />
          <span>
            <span className="font-medium">{item.name}</span>
            <span className="ml-2 rounded-full bg-slate-100 px-2 py-0.5 text-[10px] uppercase text-slate-500">{item.importance}</span>
            {item.proficiency && <span className="ml-2 text-xs text-slate-400">self-reported: {item.proficiency}</span>}
            {item.suggested_proficiency && <span className="ml-2 text-xs text-slate-400">suggested: {item.suggested_proficiency}</span>}
            {item.why_needed && <span className="mt-1 block text-xs leading-relaxed text-slate-500">{item.why_needed}</span>}
            {item.next_step && <span className="mt-1 block text-xs font-medium text-ink-600">{item.next_step}</span>}
            {tone === 'missing' && item.suggestion && <span className="mt-1 block text-xs leading-relaxed text-slate-500">{item.suggestion}</span>}
          </span>
        </li>
      ))}
    </ul>
  )
}

export default function SkillGap() {
  const [searchParams] = useSearchParams()
  const requestedCareer = searchParams.get('career')
  const [careers, setCareers] = useState([])
  const [slug, setSlug] = useState(searchParams.get('career') || '')
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    getCareers({ per_page: 50 })
      .then((data) => setCareers(data.careers))
      .catch((err) => setError(err.normalizedMessage))
  }, [])

  useEffect(() => {
    if (!requestedCareer) return
    setSlug(requestedCareer)
    generateSkillGap({ slug: requestedCareer })
      .then((data) => setResult(data))
      .catch((err) => setError(err.normalizedMessage))
  }, [requestedCareer])

  const analyse = async (event) => {
    event.preventDefault()
    if (!slug) return
    setBusy(true)
    setError('')
    try {
      const data = await generateSkillGap({ slug })
      setResult(data)
    } catch (err) {
      setError(err.normalizedMessage)
    } finally {
      setBusy(false)
    }
  }

  const analysis = result?.analysis

  return (
    <div>
      <PageHeader
        title="Skill-gap analysis"
        subtitle="Compare your self-reported skills with indicative requirements. Coverage is weighted: core = 3 (advanced), important = 2 (intermediate), helpful = 1 (beginner)."
      />

      <Card>
        <form className="flex flex-col gap-3 sm:flex-row sm:items-end" onSubmit={analyse}>
          <label className="flex-1">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Choose a career</span>
            <select value={slug} onChange={(event) => setSlug(event.target.value)} className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm">
              <option value="">Select a career…</option>
              {careers.map((career) => <option key={career.id} value={career.slug}>{career.name}</option>)}
            </select>
          </label>
          <Button type="submit" disabled={busy || !slug}><Target size={16} /> {busy ? 'Analysing…' : 'Analyse skills'}</Button>
        </form>
      </Card>

      {error && <div className="mt-4"><Alert type="error">{error}</Alert></div>}
      {!result && !error && <Card className="mt-6 text-center"><p className="text-sm text-slate-600">Choose a career to see your matching and missing skills.</p></Card>}
      {busy && !result && <div className="mt-6"><Spinner label="Comparing your skills…" /></div>}

      {analysis && (
        <div className="mt-6 grid gap-5 lg:grid-cols-[280px_1fr]">
          <Card className="text-center">
            <p className="text-xs font-bold uppercase tracking-wider text-slate-400">Weighted coverage</p>
            <div className="relative mx-auto mt-2 h-44 w-44">
              <ResponsiveContainer width="100%" height="100%">
                <RadialBarChart
                  innerRadius="72%"
                  outerRadius="100%"
                  data={[{ name: 'coverage', value: analysis.coverage_score, fill: '#4f5ce0' }]}
                  startAngle={90}
                  endAngle={-270}
                >
                  <PolarAngleAxis type="number" domain={[0, 100]} tick={false} />
                  <RadialBar background dataKey="value" cornerRadius={8} />
                </RadialBarChart>
              </ResponsiveContainer>
              <div className="pointer-events-none absolute inset-0 grid place-items-center">
                <div>
                  <p className="text-3xl font-bold text-slate-900">{analysis.coverage_score}%</p>
                  <p className="text-xs text-slate-400">of 100</p>
                </div>
              </div>
            </div>
            <p className="mt-3 text-xs text-slate-500">{analysis.career?.name}</p>
            <p className="mt-1 text-[11px] leading-5 text-slate-400">{analysis.caveat}</p>
            <Button variant="secondary" className="mt-4" to={`/student/roadmaps?career=${analysis.career?.slug}`}>Build a roadmap</Button>
          </Card>

          <div className="space-y-5">
            <div className="grid gap-5 md:grid-cols-2">
              <Card>
                <h2 className="text-base font-bold text-mint-700">Skills you already have</h2>
                <div className="mt-4"><SkillList items={analysis.matching_skills} tone="matching" /></div>
              </Card>
              <Card>
                <h2 className="text-base font-bold text-amber-700">Skills to build</h2>
                <div className="mt-4"><SkillList items={analysis.missing_skills} tone="missing" /></div>
              </Card>
            </div>

            <Card>
              <h2 className="text-base font-bold text-slate-900">Recommended learning resources</h2>
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                {analysis.recommended_resources?.length ? analysis.recommended_resources.map((resource) => (
                  <a key={resource.id} href={resource.url} target="_blank" rel="noreferrer" className="rounded-xl border border-slate-100 p-3 text-sm text-ink-600 hover:border-ink-200">
                    <span className="flex items-start justify-between gap-2 font-medium">
                      {resource.title}<ExternalLink size={14} className="mt-0.5 shrink-0" />
                    </span>
                    <span className="mt-1 block text-xs text-slate-500">{resource.provider} · {resource.duration_hours ? `${resource.duration_hours} hours` : 'self-paced'}</span>
                    <span className="mt-1 block text-[11px] text-slate-400">{resource.source_label || resource.verification_label} · {resource.freshness_label || 'Not dated'}</span>
                  </a>
                )) : <p className="text-sm text-slate-500">No resources listed for this career yet.</p>}
              </div>
              <p className="mt-4 text-xs text-slate-400">Resources are indicative and may change; verify before use.</p>
            </Card>
          </div>
        </div>
      )}
    </div>
  )
}
