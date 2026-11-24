import { useState } from 'react'
import { Link, Outlet } from 'react-router-dom'
import { GraduationCap, Menu, X } from 'lucide-react'
import Button from '../ui/Button'
import { useAuth } from '../../context/AuthContext'

const navLinks = [
  { label: 'How it works', href: '/#how-it-works' },
  { label: 'Pathways', href: '/#pathways' },
  { label: 'Features', href: '/#features' },
]

export default function PublicLayout() {
  const [open, setOpen] = useState(false)
  const { user } = useAuth()

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="sticky top-0 z-40 border-b border-slate-200/70 bg-white/85 backdrop-blur-lg">
        <div className="container-page flex h-16 items-center justify-between">
          <Link to="/" className="flex items-center gap-2.5" aria-label="PathFinder AI home">
            <span className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-ink-600 to-ink-400 text-white shadow-card">
              <GraduationCap size={20} />
            </span>
            <span className="text-lg font-bold tracking-tight text-slate-900">
              PathFinder<span className="text-ink-600">AI</span>
            </span>
          </Link>

          <nav className="hidden items-center gap-8 md:flex" aria-label="Main navigation">
            {navLinks.map((link) => (
              <a key={link.label} href={link.href} className="text-sm font-medium text-slate-600 transition hover:text-ink-600">
                {link.label}
              </a>
            ))}
          </nav>

          <div className="hidden items-center gap-2 md:flex">
            {user ? (
              <Button to={user.dashboard || '/'}>Open dashboard</Button>
            ) : (
              <>
                <Button variant="ghost" to="/login">Log in</Button>
                <Button to="/register">Start free</Button>
              </>
            )}
          </div>

          <button
            type="button"
            className="grid h-10 w-10 place-items-center rounded-xl border border-slate-200 text-slate-600 md:hidden"
            onClick={() => setOpen((value) => !value)}
            aria-expanded={open}
            aria-label="Toggle navigation"
          >
            {open ? <X size={20} /> : <Menu size={20} />}
          </button>
        </div>

        {open && (
          <div className="border-t border-slate-200 bg-white px-4 py-4 md:hidden">
            <div className="flex flex-col gap-1">
              {navLinks.map((link) => (
                <a
                  key={link.label}
                  href={link.href}
                  onClick={() => setOpen(false)}
                  className="rounded-lg px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50"
                >
                  {link.label}
                </a>
              ))}
              <div className="mt-2 grid grid-cols-2 gap-2">
                {user ? (
                  <Button to={user.dashboard || '/'}>Open dashboard</Button>
                ) : (
                  <>
                    <Button variant="secondary" to="/login">Log in</Button>
                    <Button to="/register">Start free</Button>
                  </>
                )}
              </div>
            </div>
          </div>
        )}
      </header>

      <main>
        <Outlet />
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="container-page grid gap-8 py-12 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <div className="flex items-center gap-2 font-bold text-slate-900">
              <GraduationCap size={20} className="text-ink-600" /> PathFinderAI
            </div>
            <p className="mt-3 max-w-xs text-sm leading-relaxed text-slate-500">
              Guidance for students after Class 10 — built for India's diverse education systems.
            </p>
          </div>
          <div>
            <p className="text-sm font-semibold text-slate-900">Explore</p>
            <ul className="mt-3 space-y-2 text-sm text-slate-500">
              <li><a href="/#how-it-works" className="hover:text-ink-600">How it works</a></li>
              <li><a href="/#pathways" className="hover:text-ink-600">Education pathways</a></li>
              <li><a href="/#features" className="hover:text-ink-600">Features</a></li>
            </ul>
          </div>
          <div>
            <p className="text-sm font-semibold text-slate-900">Accounts</p>
            <ul className="mt-3 space-y-2 text-sm text-slate-500">
              <li><Link to="/login" className="hover:text-ink-600">Student login</Link></li>
              <li><Link to="/register" className="hover:text-ink-600">Create account</Link></li>
            </ul>
          </div>
          <div>
            <p className="text-sm font-semibold text-slate-900">A note on guidance</p>
            <p className="mt-3 text-sm leading-relaxed text-slate-500">
              Recommendations are indicative and meant to start a conversation with parents and counsellors — not to make the final decision.
            </p>
          </div>
        </div>
        <div className="border-t border-slate-100 py-5 text-center text-xs text-slate-400">
          © {new Date().getFullYear()} PathFinderAI · Mini-project demonstration
        </div>
      </footer>
    </div>
  )
}
