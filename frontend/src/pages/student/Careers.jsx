import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import { Compass, Search } from 'lucide-react'
import Alert from '../../components/ui/Alert'
import Button from '../../components/ui/Button'
import Card from '../../components/ui/Card'
import PageHeader from '../../components/ui/PageHeader'
import Spinner from '../../components/ui/Spinner'
import { getCareers } from '../../api/careers'

export default function Careers() {
  const [careers, setCareers] = useState([])
  const [categories, setCategories] = useState([])
  const [total, setTotal] = useState(0)
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('')
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      const data = await getCareers({ q: search, category, page, per_page: 12 })
      setCareers(data.careers)
      setCategories(data.categories)
      setTotal(data.total)
    } catch (err) {
      setError(err.normalizedMessage)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, category])

  const submitSearch = (event) => {
    event.preventDefault()
    setPage(1)
    load()
  }

  const pages = Math.max(1, Math.ceil(total / 12))

  return (
    <div>
      <PageHeader
        title="Explore careers"
        subtitle="Browse labelled pathways after Class 10. Every entry includes a verification status and source note; confirm current rules before deciding."
        actions={<Button variant="secondary" to="/student/recommendations">See my matches</Button>}
      />

      <Card className="mb-6">
        <form className="flex flex-col gap-3 sm:flex-row" onSubmit={submitSearch}>
          <label className="relative flex-1">
            <span className="sr-only">Search careers</span>
            <Search className="pointer-events-none absolute left-3 top-3 text-slate-400" size={18} />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search by career name or description"
              className="w-full rounded-xl border border-slate-200 py-2.5 pl-10 pr-3 text-sm"
            />
          </label>
          <select
            value={category}
            onChange={(event) => {
              setCategory(event.target.value)
              setPage(1)
            }}
            className="rounded-xl border border-slate-200 px-3 py-2.5 text-sm"
            aria-label="Filter by category"
          >
            <option value="">All categories</option>
            {categories.map((item) => (
              <option key={item} value={item}>{item}</option>
            ))}
          </select>
          <Button type="submit">Search</Button>
        </form>
      </Card>

      {error && <Alert type="error">{error}</Alert>}
      {loading ? (
        <Spinner label="Loading careers…" />
      ) : careers.length === 0 ? (
        <Card><p className="text-sm text-slate-600">No careers matched your search.</p></Card>
      ) : (
        <>
          <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
            {careers.map((career, index) => (
              <motion.div
                key={career.id}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: Math.min(index * 0.04, 0.3) }}
              >
                <Card className="flex h-full flex-col">
                  <div className="flex items-start justify-between gap-3">
                    <span className="grid h-10 w-10 place-items-center rounded-xl bg-ink-50 text-ink-600">
                      <Compass size={19} />
                    </span>
                    <span className="rounded-full bg-amber-50 px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wide text-amber-700">
                      {career.verification_status}
                    </span>
                  </div>
                  <h2 className="mt-4 text-lg font-bold text-slate-900">{career.name}</h2>
                  <p className="mt-1 text-xs font-medium text-ink-600">{career.category}</p>
                  <p className="mt-3 line-clamp-3 flex-1 text-sm text-slate-600">{career.description}</p>
                  <dl className="mt-4 space-y-1 text-xs text-slate-500">
                    <div className="flex justify-between gap-2">
                      <dt>Route</dt><dd className="text-right font-medium text-slate-700">{career.education_pathway || '—'}</dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt>Typical duration</dt><dd className="text-right font-medium text-slate-700">{career.duration || '—'}</dd>
                    </div>
                  </dl>
                  <Link
                    to={`/student/careers/${career.slug}`}
                    className="mt-5 text-sm font-semibold text-ink-600 hover:text-ink-800"
                  >
                    View details →
                  </Link>
                </Card>
              </motion.div>
            ))}
          </div>

          {pages > 1 && (
            <div className="mt-6 flex items-center justify-center gap-3">
              <Button variant="secondary" disabled={page === 1} onClick={() => setPage((value) => value - 1)}>Previous</Button>
              <span className="text-sm text-slate-600">Page {page} of {pages} · {total} careers</span>
              <Button variant="secondary" disabled={page === pages} onClick={() => setPage((value) => value + 1)}>Next</Button>
            </div>
          )}
        </>
      )}
    </div>
  )
}
