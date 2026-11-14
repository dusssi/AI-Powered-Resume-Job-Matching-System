import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import Button from "../../components/ui/Button"
import Card from "../../components/ui/Card"
import { getRecruiterAnalytics } from "../../services/recruiterService"

function RecruiterAnalytics() {
  const [analytics, setAnalytics] = useState(null)
  const [error, setError] = useState("")
  const [loading, setLoading] = useState(true)
  const [retryKey, setRetryKey] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    getRecruiterAnalytics({ signal: controller.signal })
      .then((result) => {
        if (!controller.signal.aborted) setAnalytics(result)
      })
      .catch((requestError) => {
        if (!controller.signal.aborted) {
          setError(requestError?.message || "Unable to load operational analytics.")
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })
    return () => controller.abort()
  }, [retryKey])

  function retry() {
    setLoading(true)
    setError("")
    setAnalytics(null)
    setRetryKey((value) => value + 1)
  }

  return <main className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
    <header>
      <Link className="text-sm font-medium text-brand-700 underline" to="/recruiter">Back to recruiter dashboard</Link>
      <p className="mt-5 text-sm font-semibold uppercase tracking-wide text-ink-500">Recruiter workspace</p>
      <h1 className="mt-1 text-3xl font-bold text-ink-950">Operational analytics</h1>
      <p className="mt-2 max-w-3xl text-sm text-ink-600">Counts summarize persisted records on postings you own. They are operational totals, not hiring-quality or candidate-performance measures.</p>
    </header>

    {error && <Card className="flex flex-wrap items-center justify-between gap-3 p-4">
      <p role="alert" className="text-sm text-rose-800">{error}</p>
      <Button variant="secondary" size="sm" onClick={retry}>Retry analytics</Button>
    </Card>}
    {loading && <p role="status" className="text-sm text-ink-500">Loading operational analytics…</p>}
    {!loading && !error && analytics && <>
      <section aria-label="Operational metrics" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Metric label="Total postings" value={analytics.jobs.total} />
        <Metric label="Active postings" value={analytics.jobs.active} />
        <Metric label="Eligible applications" value={analytics.applications.total} />
        <Metric label="Shortlist records" value={analytics.shortlist.total} />
      </section>

      <Card className="space-y-4 p-5">
        <h2 className="text-lg font-semibold text-ink-950">Definitions and limitations</h2>
        <p className="text-sm text-ink-700">These are all-time totals across records currently retained for your postings; no date window or cohort filter is applied. Empty or small counts may not support comparisons.</p>
        <p className="text-sm text-ink-700">{analytics.definitions.jobs}</p>
        <p className="text-sm text-ink-700">{analytics.definitions.applications}</p>
        <p className="text-sm text-ink-700">{analytics.definitions.shortlist}</p>
        <p className="text-sm font-medium text-ink-700">This page makes no fairness, adverse-impact, or hiring-outcome claims.</p>
        <h3 className="text-sm font-semibold text-ink-900">Eligible applications by status</h3>
        {Object.keys(analytics.applications.by_status).length ? <ul className="flex flex-wrap gap-x-5 gap-y-2 text-sm text-ink-700">
          {Object.entries(analytics.applications.by_status).map(([status, count]) => <li key={status}>{status.replaceAll("_", " ")}: {count}</li>)}
        </ul> : <p className="text-sm text-ink-600">No eligible application records for your postings yet.</p>}
        <h3 className="text-sm font-semibold text-ink-900">Shortlist records by status</h3>
        {Object.keys(analytics.shortlist.by_status).length ? <ul className="flex flex-wrap gap-x-5 gap-y-2 text-sm text-ink-700">
          {Object.entries(analytics.shortlist.by_status).map(([status, count]) => <li key={status}>{status.replaceAll("_", " ")}: {count}</li>)}
        </ul> : <p className="text-sm text-ink-600">No shortlist records for your postings yet.</p>}
        <p className="text-xs text-ink-500">Snapshot generated {new Date(analytics.generated_at).toLocaleString()}</p>
      </Card>
    </>}
  </main>
}

function Metric({ label, value }) {
  return <Card className="p-4"><p className="text-xs font-medium text-ink-500">{label}</p><p className="mt-1 text-2xl font-bold text-ink-950">{value}</p></Card>
}

export default RecruiterAnalytics
