import { Link } from 'react-router-dom'

const base =
  'inline-flex items-center justify-center gap-2 rounded-xl px-5 py-2.5 text-sm font-semibold transition-all duration-200 disabled:cursor-not-allowed disabled:opacity-60'

const variants = {
  primary: 'bg-ink-600 text-white shadow-card hover:-translate-y-0.5 hover:bg-ink-700',
  secondary: 'border border-ink-200 bg-white text-ink-700 hover:border-ink-400 hover:bg-ink-50',
  ghost: 'text-slate-600 hover:bg-slate-100 hover:text-slate-900',
  mint: 'bg-mint-500 text-white shadow-card hover:bg-mint-600',
}

export default function Button({
  children,
  variant = 'primary',
  className = '',
  to,
  as = 'button',
  ...props
}) {
  const classes = `${base} ${variants[variant] || variants.primary} ${className}`
  if (to) return <Link to={to} className={classes} {...props}>{children}</Link>
  const Component = as
  return <Component className={classes} {...props}>{children}</Component>
}
