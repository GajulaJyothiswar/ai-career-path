import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import {
  ArrowRight,
  BookOpen,
  BrainCircuit,
  CheckCircle2,
  ClipboardList,
  Compass,
  GraduationCap,
  LineChart,
  MapPinned,
  Route,
  ShieldCheck,
  Sparkles,
  Target,
  Users,
} from 'lucide-react'
import Button from '../components/ui/Button'
import Card from '../components/ui/Card'
import { getHealth } from '../api/client'

const fadeUp = {
  hidden: { opacity: 0, y: 24 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.5 } },
}

const steps = [
  {
    icon: ClipboardList,
    title: 'Share your profile',
    text: 'A short, friendly questionnaire about your Class 10 result, state, interests and strengths. No marksheet upload needed.',
  },
  {
    icon: BrainCircuit,
    title: 'Get matched pathways',
    text: 'A hybrid rule-based and machine-learning engine suggests pathways and careers with clear, readable reasons.',
  },
  {
    icon: Target,
    title: 'Close the skill gap',
    text: 'See the skills you already have, the ones to build next, and a step-by-step learning roadmap.',
  },
  {
    icon: Users,
    title: 'Review with a counsellor',
    text: 'Assigned counsellors can review recommendations, add notes and personalise your roadmap.',
  },
]

const pathways = [
  { name: 'PUC / Higher Secondary', detail: 'Science · Commerce · Arts & Humanities', icon: BookOpen },
  { name: 'Diploma', detail: 'Computer Science · Mechanical · Civil · Electrical', icon: Compass },
  { name: 'ITI & Vocational', detail: 'Electrician · Fitter · Mechanic · Computer trades', icon: Route },
  { name: 'Professional pathways', detail: 'Design · Healthcare · Agriculture · Business', icon: GraduationCap },
]

const features = [
  { icon: Sparkles, title: 'Explainable recommendations', text: 'Every suggestion shows why it was made — never a black-box number.' },
  { icon: LineChart, title: 'Skill gap visualization', text: 'Charts make it easy to see coverage and missing skills at a glance.' },
  { icon: MapPinned, title: 'India-aware context', text: 'State, board and location preferences are part of the profile.' },
  { icon: ShieldCheck, title: 'Private by design', text: 'Role-based access keeps student information with the right people.' },
]

export default function Landing() {
  const [backend, setBackend] = useState('checking')

  useEffect(() => {
    let active = true
    getHealth()
      .then(() => active && setBackend('online'))
      .catch(() => active && setBackend('offline'))
    return () => { active = false }
  }, [])

  return (
    <>
      <section id="home" className="relative overflow-hidden bg-gradient-to-b from-ink-50 via-white to-slate-50">
        <div className="grid-dots absolute inset-0 opacity-60" aria-hidden="true" />
        <div className="absolute -right-40 -top-40 h-96 w-96 rounded-full bg-ink-200/40 blur-3xl" aria-hidden="true" />
        <div className="absolute -bottom-40 -left-32 h-96 w-96 rounded-full bg-mint-200/40 blur-3xl" aria-hidden="true" />

        <div className="container-page relative grid items-center gap-12 py-20 lg:grid-cols-2 lg:py-28">
          <motion.div initial="hidden" animate="visible" variants={fadeUp}>
            <div className="inline-flex items-center gap-2 rounded-full border border-ink-200 bg-white/80 px-3 py-1.5 text-xs font-semibold text-ink-700 shadow-sm">
              <Sparkles size={14} /> Built for students after Class 10
            </div>
            <h1 className="mt-6 text-4xl font-extrabold leading-[1.1] tracking-tight text-slate-900 sm:text-5xl lg:text-6xl">
              Find the right path <span className="text-gradient">after Class 10</span>
            </h1>
            <p className="mt-6 max-w-xl text-base leading-relaxed text-slate-600 sm:text-lg">
              Discover education pathways and careers that fit your interests, strengths and goals —
              then see exactly which skills to build next.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Button to="/register" className="px-6 py-3 text-base">
                Create your free profile <ArrowRight size={17} />
              </Button>
              <Button variant="secondary" to="/login" className="px-6 py-3 text-base">
                I already have an account
              </Button>
            </div>
            <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-2 text-sm text-slate-500">
              <span className="inline-flex items-center gap-2"><CheckCircle2 size={16} className="text-mint-600" /> No marksheet upload</span>
              <span className="inline-flex items-center gap-2"><CheckCircle2 size={16} className="text-mint-600" /> Works across India</span>
              <span className="inline-flex items-center gap-2">
                <span className={`h-2 w-2 rounded-full ${backend === 'online' ? 'bg-mint-500' : backend === 'offline' ? 'bg-rose-500' : 'bg-amber-400'}`} />
                API {backend === 'checking' ? 'checking…' : backend}
              </span>
            </div>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, scale: 0.96, x: 24 }}
            animate={{ opacity: 1, scale: 1, x: 0 }}
            transition={{ duration: 0.6, delay: 0.1 }}
            className="relative"
          >
            <div className="glass-card relative mx-auto max-w-lg p-6 shadow-soft sm:p-8">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Sample insight</p>
                  <p className="mt-1 text-lg font-bold text-slate-900">Software Developer</p>
                </div>
                <span className="rounded-full bg-ink-50 px-3 py-1 text-xs font-bold text-ink-700">Compatibility</span>
              </div>
              <div className="mt-6 flex items-end gap-3">
                <span className="text-5xl font-extrabold tracking-tight text-ink-600">82</span>
                <span className="mb-2 text-sm text-slate-400">/ 100 · illustrative</span>
              </div>
              <div className="mt-4 h-2.5 overflow-hidden rounded-full bg-slate-100">
                <div className="h-full w-[82%] rounded-full bg-gradient-to-r from-ink-500 to-mint-400" />
              </div>
              <div className="mt-6 grid grid-cols-2 gap-3">
                <div className="rounded-xl bg-mint-50 p-4">
                  <p className="text-xs font-semibold text-mint-700">Skills you have</p>
                  <p className="mt-2 text-sm text-mint-900">Communication · Logic</p>
                </div>
                <div className="rounded-xl bg-amber-50 p-4">
                  <p className="text-xs font-semibold text-amber-700">Skills to build</p>
                  <p className="mt-2 text-sm text-amber-900">Programming · SQL</p>
                </div>
              </div>
              <div className="mt-5 space-y-2 border-t border-slate-100 pt-5">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Why this path?</p>
                <p className="text-sm leading-relaxed text-slate-600">
                  Interest in computers and logical thinking matches this pathway's core requirements.
                </p>
              </div>
            </div>
            <div className="absolute -bottom-4 -left-2 hidden rounded-2xl border border-slate-100 bg-white px-4 py-3 shadow-card sm:block">
              <p className="text-xs text-slate-400">Learning roadmap</p>
              <p className="text-sm font-semibold text-slate-800">4 stages · 8 tasks</p>
            </div>
          </motion.div>
        </div>
      </section>

      <section id="how-it-works" className="container-page py-20">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-sm font-bold uppercase tracking-widest text-ink-600">How it works</p>
          <h2 className="mt-3 text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">From questions to a clear next step</h2>
          <p className="mt-4 text-slate-600">A guided flow that respects your time and keeps you in control.</p>
        </div>
        <div className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {steps.map((step, index) => (
            <motion.div key={step.title} initial="hidden" whileInView="visible" viewport={{ once: true }} variants={fadeUp} transition={{ delay: index * 0.07 }}>
              <Card className="h-full">
                <div className="grid h-11 w-11 place-items-center rounded-xl bg-ink-50 text-ink-600"><step.icon size={21} /></div>
                <p className="mt-5 text-xs font-bold text-slate-400">STEP {index + 1}</p>
                <h3 className="mt-1 text-lg font-bold text-slate-900">{step.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">{step.text}</p>
              </Card>
            </motion.div>
          ))}
        </div>
      </section>

      <section id="pathways" className="bg-white py-20">
        <div className="container-page">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="text-sm font-bold uppercase tracking-widest text-mint-600">Education pathways</p>
              <h2 className="mt-3 text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">Many doors after Class 10</h2>
            </div>
            <p className="max-w-md text-sm leading-relaxed text-slate-500">
              The catalogue covers academic, diploma, ITI and vocational options. Entries are labelled indicative or verified and are admin-updatable.
            </p>
          </div>
          <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {pathways.map((item) => (
              <div key={item.name} className="group rounded-2xl border border-slate-200 bg-gradient-to-b from-slate-50 to-white p-6 transition hover:-translate-y-1 hover:border-ink-300 hover:shadow-card">
                <item.icon size={22} className="text-ink-600" />
                <h3 className="mt-4 font-bold text-slate-900">{item.name}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-500">{item.detail}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="features" className="container-page py-20">
        <div className="grid gap-12 lg:grid-cols-2 lg:items-center">
          <div>
            <p className="text-sm font-bold uppercase tracking-widest text-ink-600">Why PathFinderAI</p>
            <h2 className="mt-3 text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">Guidance you can understand and trust</h2>
            <p className="mt-4 leading-relaxed text-slate-600">
              We combine transparent matching rules with a machine-learning model, then show the evidence behind each suggestion.
            </p>
            <div className="mt-7 space-y-4">
              {features.map((feature) => (
                <div key={feature.title} className="flex gap-4">
                  <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-mint-50 text-mint-700"><feature.icon size={19} /></span>
                  <div>
                    <p className="font-semibold text-slate-900">{feature.title}</p>
                    <p className="mt-1 text-sm leading-relaxed text-slate-600">{feature.text}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
          <Card className="bg-gradient-to-br from-ink-600 to-ink-800 text-white">
            <p className="text-sm font-semibold text-ink-100">A note about scores</p>
            <h3 className="mt-3 text-2xl font-bold">Compatibility ≠ certainty</h3>
            <p className="mt-4 text-sm leading-relaxed text-ink-100">
              A compatibility score reflects how well your profile matches a curated career profile.
              It is not a guarantee of admission, employment or success, and we never present it as a calibrated ML probability.
            </p>
            <div className="mt-7 grid grid-cols-2 gap-3">
              <div className="rounded-xl bg-white/10 p-4">
                <p className="text-2xl font-bold">3</p>
                <p className="mt-1 text-xs text-ink-100">user roles</p>
              </div>
              <div className="rounded-xl bg-white/10 p-4">
                <p className="text-2xl font-bold">25+</p>
                <p className="mt-1 text-xs text-ink-100">catalogue records</p>
              </div>
            </div>
            <Button to="/register" variant="mint" className="mt-7 w-full">
              Begin your profile <ArrowRight size={16} />
            </Button>
          </Card>
        </div>
      </section>
    </>
  )
}
