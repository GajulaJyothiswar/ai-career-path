export default function Card({ children, className = '', ...props }) {
  return (
    <div className={`rounded-2xl border border-slate-200/80 bg-white p-6 shadow-card ${className}`} {...props}>
      {children}
    </div>
  )
}
