import { LogOut, ShieldCheck, Sparkles } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import Button from '../../components/ui/Button'
import Card from '../../components/ui/Card'
import { useAuth } from '../../context/AuthContext'

const copy = {
  student: {
    title: 'Your career exploration starts here',
    text: 'Next, complete a short questionnaire so we can suggest pathways that fit you.',
  },
  admin: {
    title: 'Platform administration',
    text: 'Manage accounts, careers and platform data from this workspace.',
  },
  counsellor: {
    title: 'Counsellor workspace',
    text: 'Review assigned students and guide their learning plans from this workspace.',
  },
}

export default function RoleHome() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const content = copy[user?.role] || copy.student

  return (
    <div className="container-page py-12">
      <div className="mx-auto max-w-3xl">
        <Card className="p-8 text-center">
          <span className="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-ink-50 text-ink-600">
            {user?.role === 'admin' ? <ShieldCheck size={26} /> : <Sparkles size={26} />}
          </span>
          <p className="mt-5 text-xs font-bold uppercase tracking-widest text-ink-600">{user?.role}</p>
          <h1 className="mt-2 text-3xl font-bold text-slate-900">Hello, {user?.full_name}</h1>
          <p className="mt-3 text-slate-600">{content.title}</p>
          <p className="mt-1 text-sm text-slate-500">{content.text}</p>
          <Button
            variant="secondary"
            className="mt-7"
            onClick={async () => {
              await logout()
              navigate('/login')
            }}
          >
            <LogOut size={16} /> Log out
          </Button>
        </Card>
      </div>
    </div>
  )
}
