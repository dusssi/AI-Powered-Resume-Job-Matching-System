import { useEffect, useState } from "react"
import { Link } from "react-router-dom"

import JobPostingCard from "../../components/recruiter/JobPostingCard"
import JobPostingForm from "../../components/recruiter/JobPostingForm"
import Button from "../../components/ui/Button"
import Card from "../../components/ui/Card"
import Skeleton from "../../components/ui/Skeleton"
import ActivityFeed from "../../components/ActivityFeed"
import CandidatePipeline from "../../components/CandidatePipeline"
import {
  createJobPosting,
  deleteJobPosting,
  listJobPostings,
  getRecruiterAnalytics,
  getRecruiterActivity,
  updateJobPosting,
} from "../../services/recruiterService"

function RecruiterDashboard() {
  const [jobs, setJobs] = useState(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState("")
  const [retryKey, setRetryKey] = useState(0)
  const [analytics, setAnalytics] = useState(null)
  const [analyticsError, setAnalyticsError] = useState("")
  const [analyticsRetryKey, setAnalyticsRetryKey] = useState(0)
  const [activity, setActivity] = useState([])
  const [activityLoading, setActivityLoading] = useState(true)
  const [activityError, setActivityError] = useState("")
  const [activityRetryKey, setActivityRetryKey] = useState(0)

  // `editor` is null when closed, otherwise { job: JobPosting | null }.
  const [editor, setEditor] = useState(null)
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState("")
  const [notice, setNotice] = useState(null)
  const [deletingId, setDeletingId] = useState(null)

  useEffect(() => {
    let active = true
    const controller = new AbortController()

    async function load() {
      try {
        const data = await listJobPostings({ signal: controller.signal })
        if (!active) return
        setJobs(Array.isArray(data) ? data : [])
        setLoadError("")
      } catch (error) {
        if (!active || error?.name === "AbortError") return
        setJobs(null)
        setLoadError(error?.message || "Unable to load your job postings.")
      } finally {
        if (active) setLoading(false)
      }
    }

    load()

    return () => {
      active = false
      controller.abort()
    }
  }, [retryKey])

  useEffect(() => {
    let active = true
    const controller = new AbortController()

    getRecruiterAnalytics({ signal: controller.signal })
      .then((data) => {
        if (active) {
          setAnalytics(data)
          setAnalyticsError("")
        }
      })
      .catch((error) => {
        if (!active || error?.name === "AbortError") return
        setAnalytics(null)
        setAnalyticsError(error?.message || "Unable to load operational analytics.")
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [analyticsRetryKey])

  useEffect(() => {
    let active = true
    const controller = new AbortController()
    getRecruiterActivity({ limit: 10, signal: controller.signal })
      .then((rows) => {
        if (!active) return
        const labels = {
          applied: "New application received",
          submitted: "Application submitted",
          assessment: "Application moved to assessment",
          in_review: "Application moved to review",
          interview: "Application moved to interview",
          offer: "Offer stage reached",
          rejected: "Application declined",
        }
        setActivity((Array.isArray(rows) ? rows : []).map((item) => ({
          id: item.application_id,
          title: labels[item.status] || "Application updated",
          description: `${item.job_title} · Candidate reference ${String(item.candidate_reference || "").slice(0, 8)}`,
          timestamp: item.activity_at,
        })))
        setActivityError("")
      })
      .catch((error) => {
        if (!active || error?.name === "AbortError") return
        setActivity([])
        setActivityError(error?.message || "Unable to load recent application activity.")
      })
      .finally(() => { if (active) setActivityLoading(false) })
    return () => { active = false; controller.abort() }
  }, [activityRetryKey])

  function retryLoad() {
    setLoading(true)
    setLoadError("")
    setRetryKey((value) => value + 1)
  }

  function openCreate() {
    setFormError("")
    setNotice(null)
    setEditor({ job: null })
  }

  function openEdit(job) {
    setFormError("")
    setNotice(null)
    setEditor({ job })
  }

  function closeEditor() {
    setEditor(null)
    setFormError("")
  }

  async function handleSubmit(body) {
    setSaving(true)
    setFormError("")
    setNotice(null)

    try {
      if (editor?.job) {
        const updated = await updateJobPosting(editor.job.id, body)
        setJobs((current) =>
          (current ?? []).map((job) => (job.id === updated.id ? updated : job)),
        )
        setNotice({ kind: "success", text: "Job posting updated." })
      } else {
        const created = await createJobPosting(body)
        setJobs((current) => [created, ...(current ?? [])])
        setNotice({ kind: "success", text: "Job posting published." })
      }

      setEditor(null)
    } catch (error) {
      setFormError(
        error?.message || "Unable to save the job posting. Please try again.",
      )
    } finally {
      setSaving(false)
    }
  }

  async function handleDelete(job) {
    const confirmed = window.confirm(
      `Delete "${job.title}"? Its shortlist entries will also be removed. This cannot be undone.`,
    )
    if (!confirmed) return

    setDeletingId(job.id)
    setNotice(null)

    try {
      await deleteJobPosting(job.id)
      setJobs((current) => (current ?? []).filter((entry) => entry.id !== job.id))
      setEditor((current) =>
        current?.job?.id === job.id ? null : current,
      )
      setNotice({ kind: "success", text: `"${job.title}" was deleted.` })
    } catch (error) {
      setNotice({
        kind: "error",
        text: error?.message || "Unable to delete the job posting.",
      })
    } finally {
      setDeletingId(null)
    }
  }

  const total = jobs?.length ?? 0
  const active = (jobs ?? []).filter((job) => job.is_active).length
  const blind = (jobs ?? []).filter((job) => job.is_blind).length

  return (
    <div className="min-h-screen bg-canvas pb-16">
      <main id="recruiter-main" className="mx-auto max-w-7xl px-4 pt-6 sm:px-6 sm:pt-9 lg:px-8">
        <header className="relative overflow-hidden rounded-3xl bg-ink-950 px-6 py-9 text-white sm:px-10 sm:py-12">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -right-16 -top-20 size-72 rounded-full bg-brand-500/20 blur-3xl"
          />
          <div className="relative max-w-3xl">
            <p className="text-xs font-bold uppercase tracking-[0.2em] text-brand-300">
              Recruiter workspace
            </p>
            <h1 className="mt-3 text-3xl font-bold tracking-tight sm:text-4xl">
              Hire with evidence, not guesswork.
            </h1>
            <p className="mt-4 max-w-2xl text-sm leading-7 text-ink-300 sm:text-base">
              Publish roles, review candidates ranked by the platform&apos;s
              70/30 hybrid score, and run a shortlist with transparent notes.
              Every score and explanation comes from the backend.
            </p>
            <div className="mt-6 flex flex-wrap gap-3">
              <Button variant="secondary" onClick={openCreate}>
                Post a job
              </Button>
              <Link
                to="/recruiter/candidates"
                className="inline-flex items-center justify-center rounded-lg border border-ink-500 px-4 py-2.5 text-sm font-medium text-white transition-colors hover:border-white"
              >
                Search candidates
              </Link>
            </div>
          </div>
        </header>

        {notice && (
          <div
            role={notice.kind === "error" ? "alert" : "status"}
            className={`mt-6 rounded-xl border px-5 py-4 text-sm font-medium ${
              notice.kind === "error"
                ? "border-rose-200 bg-rose-50 text-rose-900"
                : "border-emerald-200 bg-emerald-50 text-emerald-900"
            }`}
          >
            {notice.text}
          </div>
        )}

        <section aria-labelledby="recruiter-analytics-heading" className="mt-8">
          <div className="mb-3">
            <h2 id="recruiter-analytics-heading" className="text-xl font-semibold text-ink-950">
              Operational snapshot
            </h2>
            <p className="mt-1 text-sm text-ink-600">
              Aggregate counts from your persisted job postings, eligible applications and shortlist records.
            </p>
          </div>
          {analyticsError ? (
            <Card className="flex flex-wrap items-center justify-between gap-3 p-4">
              <p role="alert" className="text-sm text-rose-800">{analyticsError}</p>
              <Button variant="secondary" size="sm" onClick={() => setAnalyticsRetryKey((value) => value + 1)}>
                Retry analytics
              </Button>
            </Card>
          ) : analytics ? (
            <>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <Card className="p-4"><p className="text-xs font-medium text-ink-500">Total postings</p><p className="mt-1 text-2xl font-bold text-ink-950">{analytics.jobs.total}</p></Card>
                <Card className="p-4"><p className="text-xs font-medium text-ink-500">Active postings</p><p className="mt-1 text-2xl font-bold text-ink-950">{analytics.jobs.active}</p></Card>
                <Card className="p-4"><p className="text-xs font-medium text-ink-500">Eligible applications</p><p className="mt-1 text-2xl font-bold text-ink-950">{analytics.applications.total}</p></Card>
                <Card className="p-4"><p className="text-xs font-medium text-ink-500">Shortlist records</p><p className="mt-1 text-2xl font-bold text-ink-950">{analytics.shortlist.total}</p></Card>
              </div>
              <CandidatePipeline byStatus={analytics.applications.by_status} />
              <details className="mt-3 rounded-xl border border-ink-200 bg-white px-4 py-3 text-sm text-ink-700">
                <summary className="cursor-pointer font-medium">Metric definitions and application breakdown</summary>
                <p className="mt-2">{analytics.definitions.applications}</p>
                <p className="mt-1">{analytics.definitions.shortlist}</p>
                <p className="mt-1">{analytics.definitions.jobs}</p>
                <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1">
                  {Object.entries(analytics.applications.by_status).map(([status, count]) => (
                    <li key={status}>{status.replaceAll("_", " ")}: {count}</li>
                  ))}
                </ul>
              </details>
            </>
          ) : (
            <p role="status" className="text-sm text-ink-500">Loading operational analytics…</p>
          )}
        </section>

        <div className="mt-6"><ActivityFeed title="Recent application activity" items={activity} loading={activityLoading} error={activityError} onRetry={() => { setActivityLoading(true); setActivityError(""); setActivityRetryKey((value) => value + 1) }} emptyMessage="New applications and status changes on your approved job postings will appear here." /></div>

        {editor && (
          <Card className="mt-6 p-5 sm:p-6">
            <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="text-xl font-semibold tracking-tight text-ink-950">
                  {editor.job ? "Edit job posting" : "New job posting"}
                </h2>
                <p className="mt-1 text-sm text-ink-600">
                  {editor.job
                    ? "Changes apply to future ranking views. Existing shortlist entries are kept."
                    : "The role description and required skills are used for candidate ranking."}
                </p>
              </div>
              <Button variant="ghost" size="sm" onClick={closeEditor} disabled={saving}>
                Close
              </Button>
            </div>
            <JobPostingForm
              key={editor.job?.id ?? "new"}
              job={editor.job}
              busy={saving}
              serverError={formError}
              onSubmit={handleSubmit}
              onCancel={closeEditor}
            />
          </Card>
        )}

        <section aria-labelledby="postings-heading" className="mt-10">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <h2 id="postings-heading" className="text-2xl font-bold tracking-tight text-ink-950">
                Your job postings
              </h2>
              <p className="mt-1 text-sm text-ink-600">
                {jobs
                  ? `${total} ${total === 1 ? "posting" : "postings"} · ${active} active · ${blind} blind review`
                  : "Loading your postings…"}
              </p>
            </div>
            {!editor && jobs && jobs.length > 0 && (
              <Button variant="secondary" onClick={openCreate}>
                Post a job
              </Button>
            )}
          </div>

          {loading && (
            <div className="mt-6 grid gap-5 md:grid-cols-2" aria-busy="true">
              <Skeleton className="h-64 w-full" />
              <Skeleton className="h-64 w-full" />
              <p role="status" className="sr-only">Loading job postings…</p>
            </div>
          )}

          {!loading && loadError && (
            <Card className="mt-6 p-8 text-center">
              <p className="font-semibold text-ink-900">We couldn&apos;t load your job postings.</p>
              <p className="mt-2 text-sm text-ink-600">{loadError}</p>
              <Button variant="secondary" size="sm" className="mt-4" onClick={retryLoad}>
                Try again
              </Button>
            </Card>
          )}

          {!loading && !loadError && jobs && jobs.length === 0 && (
            <Card className="mt-6 p-10 text-center">
              <h3 className="text-xl font-semibold text-ink-950">No job postings yet</h3>
              <p className="mx-auto mt-2 max-w-xl text-sm leading-6 text-ink-600">
                Create your first posting to start ranking candidates. Nothing
                is pre-filled: the description and skills you enter are what the
                backend evaluates.
              </p>
              <Button className="mt-5" onClick={openCreate}>
                Create your first job
              </Button>
            </Card>
          )}

          {!loading && !loadError && jobs && jobs.length > 0 && (
            <div className="mt-6 grid items-stretch gap-5 md:grid-cols-2">
              {jobs.map((job) => (
                <JobPostingCard
                  key={job.id}
                  job={job}
                  busy={saving || deletingId === job.id}
                  onEdit={openEdit}
                  onDelete={handleDelete}
                />
              ))}
            </div>
          )}
        </section>
      </main>
    </div>
  )
}

export default RecruiterDashboard
