import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, ExternalLink, Info } from 'lucide-react'
import Alert from '../../components/ui/Alert'
import Button from '../../components/ui/Button'
import Card from '../../components/ui/Card'
import Spinner from '../../components/ui/Spinner'
import { getCareer } from '../../api/careers'

function List({ items, empty = 'Not listed yet.' }) {
  if (!items?.length) return <p className="text-sm text-slate-500">{empty}</p>
  return (
    <ul className="flex flex-wrap gap-2">
      {items.map((item) => (
        <li key={typeof item === 'string' ? item : item.name} className="rounded-full bg-slate-100 px-3 py-1 text-xs text-slate-700">
          {typeof item === 'string' ? item : item.name}
        </li>
      ))}
    </ul>
  )
}

export default function CareerDetail() {
  const { slug } = useParams()
  const [career, setCareer] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    getCareer(slug)
      .then(setCareer)
      .catch((err) => setError(err.normalizedMessage))
  }, [slug])

  if (error) return <Alert type="error">{error}</Alert>
  if (!career) return <Spinner label="Loading career details…" />

  return (
    <div className="mx-auto max-w-5xl">
      <Link to="/student/careers" className="inline-flex items-center gap-2 text-sm font-semibold text-ink-600 hover:text-ink-800">
        <ArrowLeft size={16} /> Back to careers
      </Link>

      <div className="mt-4 flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-3xl font-bold text-slate-900">{career.name}</h1>
            <span className="rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold uppercase tracking-wide text-amber-700">
              {career.verification_status}
            </span>
          </div>
          <p className="mt-2 text-sm font-medium text-ink-600">
            {career.category} · {career.education_pathway || career.duration}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button to={`/student/skill-gap?career=${career.slug}`} variant="secondary">Analyse skill gap</Button>
          <Button to={`/student/roadmaps?career=${career.slug}`}>Build roadmap</Button>
        </div>
      </div>

      <Alert type="info">
        <span className="flex items-start gap-2">
          <Info className="mt-0.5 shrink-0" size={16} />
          <span>Indicative catalogue record. Confirm eligibility, fees and admissions with the official institution or portal before making a decision.</span>
        </span>
      </Alert>

      <div className="mt-6 grid gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <h2 className="text-lg font-bold text-slate-900">About this career</h2>
          <p className="mt-3 text-sm leading-6 text-slate-600">{career.description}</p>

          <h3 className="mt-6 text-sm font-bold text-slate-900">Indicative eligibility</h3>
          <p className="mt-2 rounded-xl bg-slate-50 p-4 text-sm text-slate-600">{career.eligibility || 'Verify with the institution.'}</p>

          <h3 className="mt-6 text-sm font-bold text-slate-900">Career opportunities</h3>
          <div className="mt-2"><List items={career.career_opportunities} /></div>

          <h3 className="mt-6 text-sm font-bold text-slate-900">Related interests and strengths</h3>
          <div className="mt-2 space-y-2">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Interests</p>
            <List items={career.related_interests} />
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Strengths</p>
            <List items={career.related_strengths} />
          </div>
        </Card>

        <div className="space-y-5">
          <Card>
            <h2 className="text-base font-bold text-slate-900">Required skills</h2>
            <div className="mt-3 space-y-3">
              {career.required_skills?.length ? career.required_skills.map((skill) => (
                <div key={skill.name} className="flex items-center justify-between gap-3 border-b border-slate-100 pb-2 last:border-0 last:pb-0">
                  <span className="text-sm text-slate-700">{skill.name}</span>
                  <span className="rounded-full bg-ink-50 px-2 py-0.5 text-[11px] font-semibold uppercase text-ink-700">{skill.importance}</span>
                </div>
              )) : <p className="text-sm text-slate-500">No skills listed.</p>}
            </div>
          </Card>

          <Card>
            <h2 className="text-base font-bold text-slate-900">Learning resources</h2>
            <div className="mt-3 space-y-3">
              {career.learning_resources?.length ? career.learning_resources.map((resource) => (
                <a
                  key={`${resource.title}-${resource.url}`}
                  href={resource.url}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-start justify-between gap-2 text-sm text-ink-600 hover:text-ink-800"
                >
                  <span><span className="font-medium">{resource.title}</span><span className="block text-xs text-slate-500">{resource.provider}</span></span>
                  <ExternalLink className="mt-0.5 shrink-0" size={14} />
                </a>
              )) : <p className="text-sm text-slate-500">No resources listed.</p>}
            </div>
            <p className="mt-4 text-xs text-slate-500">Resource list is indicative; verify cost and availability.</p>
          </Card>
        </div>
      </div>

      {career.source_reference && (
        <p className="mt-6 break-words text-xs text-slate-400">Source note: {career.source_reference}</p>
      )}
    </div>
  )
}
