import Button from '../components/ui/Button'

export default function NotFound() {
  return (
    <div className="container-page flex min-h-[60vh] flex-col items-center justify-center text-center">
      <p className="text-6xl font-black text-ink-200">404</p>
      <h1 className="mt-4 text-2xl font-bold text-slate-900">We couldn't find that page</h1>
      <p className="mt-2 max-w-md text-slate-600">The link may have changed, or this feature is still being prepared.</p>
      <Button to="/" className="mt-6">Back to home</Button>
    </div>
  )
}
