import { useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  Compass, GraduationCap, LayoutDashboard, LogOut, Map, Menu, ShieldCheck, Sparkles, Target, UserRound, X,
} from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import TenantSelector from './TenantSelector'

const navigation = {
  student: [
    { to: '/student/dashboard', label: 'Dashboard', icon: LayoutDashboard, end: true },
    { to: '/student/questionnaire', label: 'Questionnaire', icon: UserRound },
    { to: '/student/profile', label: 'My profile', icon: UserRound },
    { to: '/student/careers', label: 'Explore careers', icon: Compass },
    { to: '/student/recommendations', label: 'Recommendations', icon: Sparkles },
    { to: '/student/skill-gap', label: 'Skill gap', icon: Target },
    { to: '/student/roadmaps', label: 'Roadmaps', icon: Map },
    { to: '/student/school-consent', label: 'School & consent', icon: ShieldCheck },
  ],
  admin: [
    { to: '/admin/dashboard', label: 'Overview', icon: LayoutDashboard },
    { to: '/admin/schools', label: 'Schools', icon: GraduationCap },
  ],
  counsellor: [{ to: '/counsellor/dashboard', label: 'Overview', icon: LayoutDashboard }],
}

export default function DashboardLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const links = navigation[user?.role] || []

  const signOut = async () => {
    await logout()
    navigate('/login')
  }

  return (
    <div className="min-h-screen bg-slate-50 lg:grid lg:grid-cols-[250px_1fr]">
      <aside className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-slate-200 bg-white transition-transform lg:static lg:translate-x-0 ${open ? 'translate-x-0' : '-translate-x-full'}`}>
        <div className="flex h-16 items-center justify-between px-5">
          <Link to="/" className="flex items-center gap-2 font-bold text-slate-900">
            <span className="grid h-9 w-9 place-items-center rounded-xl bg-ink-600 text-white"><GraduationCap size={19} /></span>
            PathFinder<span className="text-ink-600">AI</span>
          </Link>
          <button type="button" className="text-slate-500 lg:hidden" onClick={() => setOpen(false)} aria-label="Close menu">
            <X size={20} />
          </button>
        </div>

        <nav className="mt-4 flex-1 space-y-1 px-3" aria-label="Dashboard navigation">
          {links.map(({ to, label, icon: Icon, end = false }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={() => setOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                  isActive ? 'bg-ink-50 text-ink-700' : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                }`
              }
            >
              <Icon size={18} /> {label}
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-slate-100 p-4">
          <button
            type="button"
            onClick={signOut}
            className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-slate-600 transition hover:bg-rose-50 hover:text-rose-700"
          >
            <LogOut size={18} /> Log out
          </button>
        </div>
      </aside>

      {open && <button type="button" className="fixed inset-0 z-40 bg-slate-900/30 lg:hidden" onClick={() => setOpen(false)} aria-label="Close menu" />}

      <div className="min-w-0">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200 bg-white/90 px-4 backdrop-blur sm:px-6">
          <div className="flex items-center gap-3">
            <button type="button" className="text-slate-600 lg:hidden" onClick={() => setOpen(true)} aria-label="Open menu">
              <Menu size={21} />
            </button>
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">{user?.role} workspace</p>
              <p className="text-sm font-semibold text-slate-900">Hello, {user?.full_name?.split(' ')[0]}</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <TenantSelector />
            {user?.is_email_verified ? (
              <span className="hidden rounded-full bg-mint-50 px-3 py-1 text-xs font-semibold text-mint-700 sm:inline">Email verified</span>
            ) : (
              <Link to="/verify-email" className="hidden rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-700 sm:inline">Verify email</Link>
            )}
            <span className="grid h-9 w-9 place-items-center rounded-full bg-ink-100 text-sm font-bold text-ink-700">
              {user?.full_name?.[0]?.toUpperCase() || 'U'}
            </span>
          </div>
        </header>

        <motion.main initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="p-4 sm:p-6 lg:p-8">
          <Outlet />
        </motion.main>
      </div>
    </div>
  )
}
