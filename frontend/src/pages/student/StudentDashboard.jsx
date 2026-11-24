import { useEffect, useState } from 'react'
import { Compass, Map, Sparkles, Target } from 'lucide-react'
import Button from '../../components/ui/Button'
import Card from '../../components/ui/Card'
import PageHeader from '../../components/ui/PageHeader'
import Spinner from '../../components/ui/Spinner'
import { getSummary } from '../../api/student'
import { getRoadmaps } from '../../api/learning'
import { useAuth } from '../../context/AuthContext'
import { guidanceGapText } from '../../utils/guidance'

const quickLinks = [
  { to: '/student/questionnaire', title: 'Questionnaire', text: 'Tell us about your interests, strengths and preferences.', icon: Sparkles },
  { to: '/student/careers', title: 'Explore careers', text: 'Browse indicative PUC, diploma, ITI and vocational routes.', icon: Compass },
  { to: '/student/recommendations', title: 'My recommendations', text: 'See ranked careers with transparent reasons.', icon: Target },
  { to: '/student/roadmaps', title: 'Learning roadmaps', text: 'Follow a staged plan and track your progress.', icon: Map },
]

export default function StudentDashboard() {
  const { user } = useAuth()
  const [summary, setSummary] = useState(null)
  const [roadmaps, setRoadmaps] = useState([])
  const [error, setError] = useState('')

  useEffect(() => {
    getSummary().then(setSummary).catch((err) => setError(err.normalizedMessage))
    getRoadmaps().then(setRoadmaps).catch(() => setRoadmaps([]))
  }, [])

  if (error) return <Card><p className="text-sm text-rose-600">{error}</p></Card>
  if (!summary) return <Spinner label="Loading your dashboard…" />

  return (
    <div>
      <PageHeader
        title={`Welcome back, ${user?.full_name?.split(' ')[0] || 'student'}`}
        subtitle="Explore pathways, understand your fit and follow a practical learning plan."
        actions={<Button to="/student/careers">Explore careers</Button>}
      />

      <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <p className="text-xs font-bold uppercase tracking-wider text-slate-400">Profile completion</p>
          <p className="mt-2 text-3xl font-bold text-slate-900">{summary.profile_completion}%</p>
          <div className="mt-3 h-2 overflow-hidden rounded-full bg-slate-100">
            <div className="h-full rounded-full bg-ink-500" style={{ width: `${summary.profile_completion}%` }} />
          </div>
        </Card>
        <Card>
          <p className="text-xs font-bold uppercase tracking-wider text-slate-400">Recommendations</p>
          <p className="mt-2 text-3xl font-bold text-slate-900">{summary.recommendation_count}</p>
          <p className="mt-2 text-xs text-slate-500">Generated with explanations</p>
        </Card>
        <Card>
          <p className="text-xs font-bold uppercase tracking-wider text-slate-400">Skill analyses</p>
          <p className="mt-2 text-3xl font-bold text-slate-900">{summary.skill_gap_count}</p>
          <p className="mt-2 text-xs text-slate-500">Coverage and priorities</p>
        </Card>
        <Card>
          <p className="text-xs font-bold uppercase tracking-wider text-slate-400">Active roadmaps</p>
          <p className="mt-2 text-3xl font-bold text-slate-900">{roadmaps.filter((item) => item.status === 'active').length}</p>
          <p className="mt-2 text-xs text-slate-500">Track tasks as you learn</p>
        </Card>
      </div>

      {!summary.onboarding_completed && (
        <div className="mt-6">
          <Card className="border-amber-200 bg-amber-50">
            <h2 className="text-base font-bold text-amber-900">Finish your questionnaire first</h2>
            <p className="mt-1 text-sm text-amber-800">Recommendations become available once your profile is complete.</p>
            <Button className="mt-4" to="/student/questionnaire">Complete questionnaire</Button>
          </Card>
        </div>
      )}

      {summary.onboarding_completed && guidanceGapText(summary.missing_guidance_fields) && (
        <div className="mt-6">
          <Card className="border-ink-100 bg-ink-50/60">
            <h2 className="text-base font-bold text-ink-800">Make your explanations more specific</h2>
            <p className="mt-1 text-sm text-slate-600">
              {guidanceGapText(summary.missing_guidance_fields)} These answers are optional; your existing recommendations stay available.
            </p>
            <Button variant="secondary" className="mt-3" to="/student/questionnaire">Update questionnaire</Button>
          </Card>
        </div>
      )}

      <div className="mt-6 grid gap-5 lg:grid-cols-2">
        {quickLinks.map(({ to, title, text, icon: Icon }) => (
          <Card key={to} className="transition hover:-translate-y-0.5 hover:shadow-soft">
            <div className="flex items-start gap-4">
              <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-ink-50 text-ink-600"><Icon size={20} /></span>
              <div>
                <h2 className="text-base font-bold text-slate-900">{title}</h2>
                <p className="mt-1 text-sm text-slate-600">{text}</p>
                <Button variant="ghost" className="mt-3 px-0 py-1 text-xs" to={to}>Open →</Button>
              </div>
            </div>
          </Card>
        ))}
      </div>

      {roadmaps.length > 0 && (
        <Card className="mt-6">
          <h2 className="text-base font-bold text-slate-900">Your learning progress</h2>
          <div className="mt-4 space-y-3">
            {roadmaps.slice(0, 5).map((roadmap) => (
              <div key={roadmap.id} className="flex items-center gap-4">
                <p className="w-40 shrink-0 truncate text-sm text-slate-700">{roadmap.career?.name}</p>
                <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-100">
                  <div className="h-full rounded-full bg-mint-500" style={{ width: `${roadmap.progress_percent}%` }} />
                </div>
                <span className="w-12 text-right text-xs text-slate-500">{roadmap.progress_percent}%</span>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  )
}
