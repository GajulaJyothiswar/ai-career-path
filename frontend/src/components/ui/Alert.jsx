const styles = {
  error: 'border-rose-200 bg-rose-50 text-rose-700',
  success: 'border-mint-200 bg-mint-50 text-mint-800',
  info: 'border-ink-200 bg-ink-50 text-ink-800',
}

export default function Alert({ type = 'info', children }) {
  return <div className={`rounded-xl border px-4 py-3 text-sm ${styles[type] || styles.info}`}>{children}</div>
}
