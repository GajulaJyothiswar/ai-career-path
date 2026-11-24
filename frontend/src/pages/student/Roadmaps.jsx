import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Check, Circle, Clock3, Map, Play } from 'lucide-react'
import Alert from '../../components/ui/Alert'
import Button from '../../components/ui/Button'
import Card from '../../components/ui/Card'
import PageHeader from '../../components/ui/PageHeader'
import Spinner from '../../components/ui/Spinner'
import { getCareers } from '../../api/careers'
import { generateRoadmap, getRoadmaps, updateRoadmapStatus, updateRoadmapTask } from '../../api/learning'
import { taskKindLabel } from '../../utils/guidance'

const STAGE_NAMES = {
  1: 'Check the route',
  2: 'Build core foundations',
  3: 'Practise important skills',
  4: 'Round out useful skills',
  5: 'Review and apply',
}

const STATUS_OPTIONS = [
  { value: 'pending', label: 'Pending', icon: Circle },
  { value: 'in_progress', label: 'In progress', icon: Play },
  { value: 'completed', label: 'Completed', icon: Check },
  { value: 'skipped', label: 'Skipped', icon: Clock3 },
]

export default function Roadmaps() {
  const [searchParams] = useSearchParams()
  const requestedCareer = searchParams.get('career')
  const [careers, setCareers] = useState([])
  const [slug, setSlug] = useState(requestedCareer || '')
  const [roadmaps, setRoadmaps] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  useEffect(() => {
    getCareers({ per_page: 50 }).then((data) => setCareers(data.careers)).catch((err) => setError(err.normalizedMessage))
    getRoadmaps().then((data) => {
      setRoadmaps(data)
      if (data.length) setSelectedId(data[0].id)
    }).catch((err) => setError(err.normalizedMessage))
  }, [])

  useEffect(() => {
    if (!requestedCareer) return
    setSlug(requestedCareer)
    setBusy(true)
    generateRoadmap({ slug: requestedCareer })
      .then((data) => {
        setRoadmaps((items) => [data.roadmap, ...items.filter((item) => item.id !== data.roadmap.id)])
        setSelectedId(data.roadmap.id)
        setMessage(data.message)
      })
      .catch((err) => setError(err.normalizedMessage))
      .finally(() => setBusy(false))
  }, [requestedCareer])

  const roadmap = roadmaps.find((item) => item.id === selectedId) || null

  const create = async (event) => {
    event.preventDefault()
    if (!slug) return
    setBusy(true)
    setError('')
    try {
      const data = await generateRoadmap({ slug })
      setRoadmaps((items) => [data.roadmap, ...items.filter((item) => item.id !== data.roadmap.id)])
      setSelectedId(data.roadmap.id)
      setMessage(data.message)
    } catch (err) {
      setError(err.normalizedMessage)
    } finally {
      setBusy(false)
    }
  }

  const setTaskStatus = async (task, status) => {
    if (!roadmap) return
    try {
      const data = await updateRoadmapTask(roadmap.id, task.id, status)
      setRoadmaps((items) => items.map((item) => item.id === roadmap.id ? { ...item, progress_percent: data.progress_percent } : item))
      setRoadmaps((items) => items.map((item) => item.id === roadmap.id
        ? { ...item, tasks: item.tasks.map((entry) => entry.id === task.id ? data.task : entry) }
        : item))
    } catch (err) {
      setError(err.normalizedMessage)
    }
  }

  const changeRoadmapStatus = async (status) => {
    if (!roadmap) return
    try {
      const updated = await updateRoadmapStatus(roadmap.id, status)
      setRoadmaps((items) => items.map((item) => item.id === roadmap.id ? updated : item))
    } catch (err) {
      setError(err.normalizedMessage)
    }
  }

  const stages = roadmap
    ? [...new Set(roadmap.tasks.map((task) => task.stage))].sort((a, b) => a - b)
    : []

  return (
    <div>
      <PageHeader
        title="Learning roadmaps"
        subtitle="A staged, editable plan based on the skills a career needs. Mark tasks as you progress; your updates are preserved."
      />

      <Card>
        <form className="flex flex-col gap-3 sm:flex-row sm:items-end" onSubmit={create}>
          <label className="flex-1">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Career</span>
            <select value={slug} onChange={(event) => setSlug(event.target.value)} className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm">
              <option value="">Select a career…</option>
              {careers.map((career) => <option key={career.id} value={career.slug}>{career.name}</option>)}
            </select>
          </label>
          <Button type="submit" disabled={busy || !slug}><Map size={16} /> {busy ? 'Working…' : 'Generate roadmap'}</Button>
        </form>
      </Card>

      {error && <div className="mt-4"><Alert type="error">{error}</Alert></div>}
      {message && <div className="mt-4"><Alert type="success">{message}</Alert></div>}
      {busy && !roadmap && <div className="mt-6"><Spinner label="Building your roadmap…" /></div>}

      {!busy && roadmaps.length === 0 && (
        <Card className="mt-6 text-center"><p className="text-sm text-slate-600">No roadmaps yet. Choose a career above to create one.</p></Card>
      )}

      {roadmap && (
        <div className="mt-6 grid gap-5 lg:grid-cols-[260px_1fr]">
          <div className="space-y-4">
            <Card>
              <h2 className="text-xs font-bold uppercase tracking-wider text-slate-400">Your roadmaps</h2>
              <div className="mt-3 space-y-2">
                {roadmaps.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setSelectedId(item.id)}
                    className={`w-full rounded-xl px-3 py-2 text-left text-sm ${item.id === selectedId ? 'bg-ink-50 font-semibold text-ink-700' : 'text-slate-600 hover:bg-slate-50'}`}
                  >
                    {item.career?.name}
                    <span className="block text-xs font-normal text-slate-400">{item.progress_percent}% complete</span>
                  </button>
                ))}
              </div>
            </Card>

            <Card>
              <p className="text-xs font-bold uppercase tracking-wider text-slate-400">Progress</p>
              <p className="mt-2 text-3xl font-bold text-slate-900">{roadmap.progress_percent}%</p>
              <div className="mt-2 h-2.5 overflow-hidden rounded-full bg-slate-100">
                <div className="h-full rounded-full bg-mint-500 transition-all" style={{ width: `${roadmap.progress_percent}%` }} />
              </div>
              <select
                value={roadmap.status}
                onChange={(event) => changeRoadmapStatus(event.target.value)}
                className="mt-4 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                aria-label="Roadmap status"
              >
                {['active', 'paused', 'completed', 'archived'].map((status) => <option key={status} value={status}>{status}</option>)}
              </select>
              <p className="mt-3 text-[11px] leading-5 text-slate-400">{roadmap.review_note}</p>
            </Card>
          </div>

          <div className="space-y-5">
            {stages.map((stage) => (
              <Card key={stage}>
                <div className="flex items-center justify-between">
                  <h2 className="text-base font-bold text-slate-900">Stage {stage}: {STAGE_NAMES[stage] || 'Next steps'}</h2>
                  <span className="text-xs text-slate-400">{roadmap.tasks.filter((task) => task.stage === stage).length} tasks</span>
                </div>
                <div className="mt-4 space-y-3">
                  {roadmap.tasks.filter((task) => task.stage === stage).map((task) => (
                    <div key={task.id} className="rounded-xl border border-slate-100 p-4">
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div>
                          <p className="text-sm font-semibold text-slate-800">{task.title}</p>
                          <p className="mt-1 text-xs text-slate-500">{task.description}</p>
                          {task.counsellor_notes && (
                            <p className="mt-2 rounded-lg bg-ink-50 px-3 py-2 text-xs text-ink-700">
                              Counsellor note: {task.counsellor_notes}
                            </p>
                          )}
                        </div>
                        <div className="flex shrink-0 flex-col items-end gap-1">
                          <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${task.priority === 'high' ? 'bg-rose-50 text-rose-700' : task.priority === 'medium' ? 'bg-amber-50 text-amber-700' : 'bg-slate-100 text-slate-600'}`}>
                            {task.priority}
                          </span>
                          <span className="rounded-full bg-ink-50 px-2 py-0.5 text-[10px] font-semibold uppercase text-ink-600">
                            {taskKindLabel(task.task_kind)}
                          </span>
                        </div>
                      </div>
                      <div className="mt-3 flex flex-wrap items-center gap-3">
                        <select
                          value={task.status}
                          onChange={(event) => setTaskStatus(task, event.target.value)}
                          className="rounded-lg border border-slate-200 px-2 py-1.5 text-xs"
                          aria-label={`Status for ${task.title}`}
                        >
                          {STATUS_OPTIONS.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
                        </select>
                        <span className="text-xs text-slate-400">{task.estimated_duration}</span>
                        {task.resource && (
                          <a href={task.resource.url} target="_blank" rel="noreferrer" className="text-xs font-medium text-ink-600 hover:underline">
                            {task.resource.title} ↗
                          </a>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </Card>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
