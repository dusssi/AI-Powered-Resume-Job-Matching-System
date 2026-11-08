import { useEffect, useState } from "react"
import { Link, useParams } from "react-router-dom"

import CandidateProfileView from "../../components/recruiter/CandidateProfileView"
import ShortlistEditor from "../../components/recruiter/ShortlistEditor"
import Badge from "../../components/ui/Badge"
import Button from "../../components/ui/Button"
import Card from "../../components/ui/Card"
import Skeleton from "../../components/ui/Skeleton"
import {
  experienceLevelLabel,
  formatExperienceYears,
  shortlistStatusLabel,
  shortlistStatusTone,
} from "../../utils/recruiter"
import {
  getCandidateDetail,
  getJobPosting,
  listShortlist,
  removeShortlistEntry,
  saveShortlistEntry,
} from "../../services/recruiterService"

function RecruiterCandidateDetailPage({ jobId, candidateId }) {
  const [job, setJob] = useState(null)
  const [detail, setDetail] = useState(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState("")
  const [retryKey, setRetryKey] = useState(0)

  const [shortlistEntry, setShortlistEntry] = useState(null)
  const [shortlistLoading, setShortlistLoading] = useState(true)
  const [shortlistError, setShortlistError] = useState("")
  const [shortlistRetryKey, setShortlistRetryKey] = useState(0)
  const [shortlistBusy, setShortlistBusy] = useState(false)

  const [notice, setNotice] = useState(null)

  useEffect(() => {
    let active = true
    const controller = new AbortController()

    async function load() {
      try {
        const [posting, candidate] = await Promise.all([
          getJobPosting(jobId, { signal: controller.signal }),
          getCandidateDetail(candidateId, jobId, {
            signal: controller.signal,
          }),
        ])
        if (!active) return
        setJob(posting)
        setDetail(candidate)
        setLoadError("")
      } catch (error) {
        if (!active || error?.name === "AbortError") return
        setJob(null)
        setDetail(null)
        setLoadError(error?.message || "Unable to load this candidate profile.")
      } finally {
        if (active) setLoading(false)
      }
    }

    load()

    return () => {
      active = false
      controller.abort()
    }
  }, [jobId, candidateId, retryKey])

  useEffect(() => {
    let active = true
    const controller = new AbortController()

    async function loadShortlist() {
      try {
        const entries = await listShortlist(jobId, {
          signal: controller.signal,
        })
        if (!active) return
        const entry =
          (Array.isArray(entries) ? entries : []).find(
            (row) => row.candidate_ref === candidateId
              || String(row.candidate_user_id) === candidateId,
          ) ?? null
        setShortlistEntry(entry)
        setShortlistError("")
      } catch (error) {
        if (!active || error?.name === "AbortError") return
        setShortlistEntry(null)
        setShortlistError(error?.message || "Unable to load the shortlist.")
      } finally {
        if (active) setShortlistLoading(false)
      }
    }

    loadShortlist()

    return () => {
      active = false
      controller.abort()
    }
  }, [jobId, candidateId, shortlistRetryKey])

  function retryLoad() {
    setLoading(true)
    setLoadError("")
    setRetryKey((value) => value + 1)
  }

  function retryShortlist() {
    setShortlistLoading(true)
    setShortlistError("")
    setShortlistRetryKey((value) => value + 1)
  }

  async function saveReview(status, note) {
    setShortlistBusy(true)
    setNotice(null)

    try {
      const saved = await saveShortlistEntry(jobId, candidateId, {
        status,
        note,
      })
      setShortlistEntry(saved)
      setNotice({
        kind: "success",
        text: shortlistEntry
          ? "Review saved."
          : "Candidate added to the shortlist.",
      })
      return saved
    } finally {
      setShortlistBusy(false)
    }
  }

  async function removeReview() {
    setShortlistBusy(true)
    setNotice(null)

    try {
      await removeShortlistEntry(jobId, candidateId)
      setShortlistEntry(null)
      setNotice({ kind: "success", text: "Candidate removed from the shortlist." })
    } finally {
      setShortlistBusy(false)
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-canvas px-4 py-10 sm:px-6">
        <div className="mx-auto max-w-6xl space-y-4" aria-busy="true">
          <Skeleton className="h-40 w-full" />
          <Skeleton className="h-72 w-full" />
          <p role="status" className="sr-only">Loading the candidate profile…</p>
        </div>
      </div>
    )
  }

  if (loadError) {
    return (
      <div className="min-h-screen bg-canvas px-4 py-10 sm:px-6">
        <div className="mx-auto max-w-3xl">
          <Link
            to={`/recruiter/jobs/${jobId}?tab=ranked`}
            className="text-sm font-medium text-brand-700 hover:text-brand-800"
          >
            ← Back to ranked candidates
          </Link>
          <Card className="mt-4 p-8 text-center">
            <h1 className="text-xl font-semibold text-ink-950">
              We couldn&apos;t load this candidate profile
            </h1>
            <p className="mt-2 text-sm text-ink-600">{loadError}</p>
            <Button variant="secondary" size="sm" className="mt-4" onClick={retryLoad}>
              Try again
            </Button>
          </Card>
        </div>
      </div>
    )
  }

  if (!job || !detail) return null

  const blind = Boolean(job.is_blind)
  const displayName = blind ? "Hidden candidate" : detail.name
  const meta = [
    blind ? null : detail.headline,
    experienceLevelLabel(detail.experience_level),
    formatExperienceYears(detail.total_experience_years),
  ].filter(Boolean)

  return (
    <div className="min-h-screen bg-canvas pb-16">
      <main className="mx-auto max-w-6xl px-4 pt-6 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <Link
            to={`/recruiter/jobs/${job.id}?tab=ranked`}
            className="text-sm font-medium text-brand-700 hover:text-brand-800"
          >
            ← Back to ranked candidates
          </Link>
          <Link
            to={`/recruiter/jobs/${job.id}?tab=shortlist`}
            className="text-sm font-medium text-ink-600 hover:text-ink-900"
          >
            Open shortlist
          </Link>
        </div>

        <header className="mt-4 rounded-3xl border border-ink-200 bg-white p-6 shadow-sm sm:p-8">
          <p className="text-xs font-bold uppercase tracking-[0.2em] text-brand-700">
            Profile review · {job.title}
          </p>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-ink-950 sm:text-3xl">
              {displayName}
            </h1>
            {blind && <Badge tone="info">Blind review</Badge>}
            {shortlistEntry && (
              <Badge tone={shortlistStatusTone(shortlistEntry.status)}>
                {shortlistStatusLabel(shortlistEntry.status)}
              </Badge>
            )}
          </div>
          {meta.length > 0 && (
            <p className="mt-2 text-sm text-ink-600">{meta.join(" · ")}</p>
          )}
          <p className="mt-3 text-xs leading-5 text-ink-500">
            This profile is scoped to the selected posting. Ranked results,
            shortlist responses and this page all apply the same blind-hiring flag.
          </p>
        </header>

        {notice && (
          <div
            role={notice.kind === "error" ? "alert" : "status"}
            className={`mt-5 rounded-xl border px-5 py-4 text-sm font-medium ${
              notice.kind === "error"
                ? "border-rose-200 bg-rose-50 text-rose-900"
                : "border-emerald-200 bg-emerald-50 text-emerald-900"
            }`}
          >
            {notice.text}
          </div>
        )}

        <div className="mt-6 grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,360px)]">
          <div className="min-w-0">
            <CandidateProfileView detail={detail} blind={blind} />
          </div>

          <aside className="min-w-0 space-y-4 lg:sticky lg:top-6">
            {shortlistLoading ? (
              <Card className="p-5" aria-busy="true">
                <Skeleton className="h-6 w-2/3" />
                <Skeleton className="mt-4 h-10 w-full" />
                <Skeleton className="mt-3 h-24 w-full" />
                <p role="status" className="sr-only">Loading shortlist review…</p>
              </Card>
            ) : shortlistError ? (
              <Card className="p-5">
                <h2 className="text-lg font-semibold text-ink-950">Shortlist unavailable</h2>
                <p role="alert" className="mt-2 text-sm text-rose-800">
                  {shortlistError}
                </p>
                <p className="mt-2 text-xs text-ink-500">
                  Review controls stay disabled until the current state is known,
                  so an existing note cannot be overwritten by accident.
                </p>
                <Button variant="secondary" size="sm" className="mt-3" onClick={retryShortlist}>
                  Try again
                </Button>
              </Card>
            ) : (
              <ShortlistEditor
                key={shortlistEntry ? `${shortlistEntry.id}-${shortlistEntry.updated_at}` : "new"}
                candidateName={displayName}
                entry={shortlistEntry}
                busy={shortlistBusy}
                onSave={saveReview}
                onRemove={removeReview}
              />
            )}

            <Card className="p-5">
              <h2 className="text-sm font-semibold text-ink-900">Job context</h2>
              <p className="mt-2 text-sm text-ink-700">{job.title}</p>
              <p className="mt-1 text-xs text-ink-500">
                {job.company || "Company not specified"}
                {job.is_active ? " · Active" : " · Closed"}
              </p>
              <Link
                to={`/recruiter/jobs/${job.id}`}
                className="mt-3 inline-block text-sm font-medium text-brand-700 hover:text-brand-800"
              >
                View ranked candidates
              </Link>
            </Card>
          </aside>
        </div>
      </main>
    </div>
  )
}

// Remount on a different candidate/job so a previous profile or review
// can never appear under the new route while its data is loading.
function RecruiterCandidateDetail() {
  const { jobId, candidateId } = useParams()

  return (
    <RecruiterCandidateDetailPage
      key={`${jobId}:${candidateId}`}
      jobId={jobId}
      candidateId={candidateId}
    />
  )
}

export default RecruiterCandidateDetail
