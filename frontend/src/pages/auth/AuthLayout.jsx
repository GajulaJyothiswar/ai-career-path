import { Link } from 'react-router-dom'
import { GraduationCap, ShieldCheck, Sparkles, Target } from 'lucide-react'

export default function AuthLayout({ title, subtitle, children, footer }) {
  return (
    <div className="min-h-screen bg-slate-50 lg:grid lg:grid-cols-[1fr_1.05fr]">
      <div className="relative hidden flex-col justify-between overflow-hidden bg-gradient-to-br from-ink-700 via-ink-600 to-ink-800 p-12 text-white lg:flex">
        <div className="grid-dots absolute inset-0 opacity-25" aria-hidden="true" />
        <Link to="/" className="relative flex items-center gap-3 text-xl font-bold">
          <span className="grid h-10 w-10 place-items-center rounded-xl bg-white/15 backdrop-blur">
            <GraduationCap size={22} />
          </span>
          PathFinder<span className="text-mint-300">AI</span>
        </Link>

        <div className="relative max-w-lg">
          <div className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1.5 text-xs font-semibold text-ink-100">
            <Sparkles size={14} /> Career clarity starts here
          </div>
          <h2 className="mt-6 text-4xl font-bold leading-tight">
            Your interests deserve a path that fits.
          </h2>
          <p className="mt-4 leading-relaxed text-ink-100">
            Answer a few guided questions, understand your options, and build a learning plan you can actually follow.
          </p>
          <div className="mt-10 space-y-5">
            <div className="flex items-start gap-3">
              <span className="mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-white/10"><Target size={17} /></span>
              <div>
                <p className="font-semibold">Explainable matches</p>
                <p className="text-sm text-ink-100">Know exactly why a pathway was suggested.</p>
              </div>
            </div>
            <div className="flex items-start gap-3">
              <span className="mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-white/10"><ShieldCheck size={17} /></span>
              <div>
                <p className="font-semibold">Private and role-based</p>
                <p className="text-sm text-ink-100">Your profile is only visible to you and authorised counsellors.</p>
              </div>
            </div>
          </div>
        </div>

        <p className="relative text-xs text-ink-200">
          Indicative guidance for students after Class 10 across India.
        </p>
      </div>

      <div className="flex items-center justify-center px-4 py-10 sm:px-8">
        <div className="w-full max-w-md">
          <Link to="/" className="mb-8 flex items-center gap-2 text-lg font-bold text-slate-900 lg:hidden">
            <span className="grid h-9 w-9 place-items-center rounded-xl bg-ink-600 text-white"><GraduationCap size={19} /></span>
            PathFinder<span className="text-ink-600">AI</span>
          </Link>
          <h1 className="text-3xl font-bold tracking-tight text-slate-900">{title}</h1>
          {subtitle && <p className="mt-2 text-sm leading-relaxed text-slate-600">{subtitle}</p>}
          <div className="mt-8">{children}</div>
          {footer && <div className="mt-6 text-center text-sm text-slate-500">{footer}</div>}
        </div>
      </div>
    </div>
  )
}
