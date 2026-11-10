import { useEffect, useState } from "react"
import { Link, useParams, useSearchParams } from "react-router-dom"

import RankedCandidateCard from "../../components/recruiter/RankedCandidateCard"
import ShortlistEntryCard from "../../components/recruiter/ShortlistEntryCard"
import Badge from "../../components/ui/Badge"
import Button from "../../components/ui/Button"
import Card from "../../components/ui/Card"
import Skeleton from "../../components/ui/Skeleton"
import {
  employmentTypeLabel,
  formatDate,
  jobLocation,
  SCORING_NOTE,
  shortlistStatusLabel,
  workModeLabel,
} from "../../utils/recruiter"
import {
  getJobPosting,
  getRankedCandidates,
  listShortlist,
  removeShortlistEntry,
  saveShortlistEntry,
} from "../../services/recruiterService"
import { listRecruiterApplications, updateRecruiterApplication } from "../../services/api"

function RecruiterJobWorkspacePage({ jobId }) {
  const [searchParams] = useSearchParams()
  const tab = ["shortlist", "applications"].includes(searchParams.get("tab")) ? searchParams.get("tab") : "ranked"

  const [job, setJob] = useState(null)
  const [ranked, setRanked] = useState(null)
  const [rankedError, setRankedError] = useState("")
  const [rankedLoadedKey, setRankedLoadedKey] = useState("")
  const [loadedJobId, setLoadedJobId] = useState(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState("")
  const [retryKey, setRetryKey] = useState(0)

  const [shortlist, setShortlist] = useState(null)
  const [shortlistLoading, setShortlistLoading] = useState(false)
  const [shortlistError, setShortlistError] = useState("")
  const [shortlistRetryKey, setShortlistRetryKey] = useState(0)

  const [shortlistBusyId, setShortlistBusyId] = useState(null)
  const [notice, setNotice] = useState(null)
  const [applications, setApplications] = useState(null)
  const [applicationsError, setApplicationsError] = useState("")

  useEffect(() => {
    let active = true
    const controller = new AbortController()

    async function load() {
      try {
        const posting = await getJobPosting(jobId, { signal: controller.signal })
        if (!active) return
        setJob(posting)
        setLoadError("")
      } catch (error) {
        if (!active || error?.name === "AbortError") return
        setJob(null)
        setLoadError(error?.message || "Unable to load this job.")
      } finally {
        if (active) {
          setLoadedJobId(jobId)
          setLoading(false)
        }
      }
    }

    load()

    return () => {
      active = false
      controller.abort()
    }
  }, [jobId, retryKey])

  useEffect(() => {
    if (tab !== "ranked") return undefined

    let active = true
    const controller = new AbortController()
    const requestKey = `${jobId}:${retryKey}`

    async function loadRanking() {
      try {
        const ranking = await getRankedCandidates(jobId, { signal: controller.signal })
        if (!active) return
        setRanked(ranking)
        setRankedError("")
      } catch (error) {
        if (!active || error?.name === "AbortError") return
        setRanked(null)
        setRankedError(error?.message || "Unable to load ranked candidates.")
      } finally {
        if (active) setRankedLoadedKey(requestKey)
      }
    }

    loadRanking()

    return () => {
      active = false
      controller.abort()
    }
  }, [tab, jobId, retryKey])

  useEffect(() => {
    if (tab !== "shortlist" || !job) return undefined

    let active = true
    const controller = new AbortController()

    async function loadShortlist() {
      try {
        const entries = await listShortlist(jobId, { signal: controller.signal })
        if (!active) return
        setShortlist(Array.isArray(entries) ? entries : [])
        setShortlistError("")
      } catch (error) {
        if (!active || error?.name === "AbortError") return
        setShortlist(null)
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
  }, [tab, job, jobId, shortlistRetryKey])

  useEffect(() => {
    if (tab !== "applications" || !job) return undefined
    let active = true
    listRecruiterApplications(job.id).then((rows) => { if (active) { setApplications(rows || []); setApplicationsError("") } }).catch((error) => { if (active) setApplicationsError(error.message || "Unable to load applications.") })
    return () => { active = false }
  }, [tab, job])

  async function changeApplicationStatus(application, status) {
    try {
      const saved = await updateRecruiterApplication(application.id, status)
      setApplications((current) => current.map((row) => row.id === saved.id ? { ...row, status: saved.status } : row))
      setNotice({ kind: "success", text: "Application status updated." })
    } catch (error) { setNotice({ kind: "error", text: error.message || "Unable to update application." }) }
  }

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

  function setRankedStatus(candidateUserId, status) {
    setRanked((current) => {
      if (!current) return current

      return {
        ...current,
        candidates: current.candidates.map((candidate) =>
          (candidate.candidate_ref ?? candidate.user_id) === candidateUserId
            ? { ...candidate, shortlist_status: status }
            : candidate,
        ),
      }
    })
  }

  async function addToShortlist(candidate) {
    if (!job) return

    const candidateIdentifier = candidate.candidate_ref ?? candidate.user_id
    setShortlistBusyId(candidateIdentifier)
    setNotice(null)

    try {
      const saved = await saveShortlistEntry(job.id, candidateIdentifier, {
        status: "new",
        note: null,
      })
      setRankedStatus(candidateIdentifier, saved.status)
      const displayName = job.is_blind ? "Hidden candidate" : candidate.name
      setNotice({
        kind: "success",
        text: `${displayName} was added to the shortlist with status "${shortlistStatusLabel(saved.status)}".`,
      })
    } catch (error) {
      setNotice({
        kind: "error",
        text: error?.message || "Unable to add this candidate to the shortlist.",
      })
    } finally {
      setShortlistBusyId(null)
    }
  }

  async function saveReview(entry, status, note) {
    if (!job) return

    setShortlistBusyId(entry.id)
    setNotice(null)

    try {
      const candidateIdentifier = entry.candidate_ref ?? entry.candidate_user_id
      const saved = await saveShortlistEntry(job.id, candidateIdentifier, {
        status,
        note,
      })
      setShortlist((current) =>
        (current ?? []).map((row) => (row.id === saved.id ? saved : row)),
      )
      setRankedStatus(saved.candidate_ref ?? saved.candidate_user_id, saved.status)
      setNotice({ kind: "success", text: "Review saved." })
      return saved
    } finally {
      setShortlistBusyId(null)
    }
  }

  async function removeFromShortlist(entry) {
    if (!job) return

    setShortlistBusyId(entry.id)
    setNotice(null)

    try {
      const candidateIdentifier = entry.candidate_ref ?? entry.candidate_user_id
      await removeShortlistEntry(job.id, candidateIdentifier)
      setShortlist((current) =>
        (current ?? []).filter((row) => row.id !== entry.id),
      )
      setRankedStatus(candidateIdentifier, null)
      setNotice({ kind: "success", text: "Candidate removed from the shortlist." })
    } finally {
      setShortlistBusyId(null)
    }
  }

  const jobLoading = loading || loadedJobId !== jobId
  const rankingLoading = tab === "ranked" && rankedLoadedKey !== `${jobId}:${retryKey}`

  if (jobLoading || rankingLoading) {
    return (
      <div className="min-h-screen bg-canvas px-4 py-10 sm:px-6">
        <div className="mx-auto max-w-5xl space-y-4" aria-busy="true">
          <Skeleton className="h-36 w-full" />
          <Skeleton className="h-56 w-full" />
          <Skeleton className="h-56 w-full" />
          <p role="status" className="sr-only">Loading the job workspace…</p>
        </div>
      </div>
    )
  }

  if (loadError) {
    return (
      <div className="min-h-screen bg-canvas px-4 py-10 sm:px-6">
        <div className="mx-auto max-w-3xl">
          <Link to="/recruiter" className="text-sm font-medium text-brand-700 hover:text-brand-800">
            ← Back to job postings
          </Link>
          <Card className="mt-4 p-8 text-center">
            <h1 className="text-xl font-semibold text-ink-950">We couldn&apos;t load this job</h1>
            <p className="mt-2 text-sm text-ink-600">{loadError}</p>
            <Button variant="secondary" size="sm" className="mt-4" onClick={retryLoad}>
              Try again
            </Button>
          </Card>
        </div>
      </div>
    )
  }

  if (tab === "ranked" && rankedError) {
    return (
      <div className="min-h-screen bg-canvas px-4 py-10 sm:px-6">
        <div className="mx-auto max-w-3xl">
          <Link to="/recruiter" className="text-sm font-medium text-brand-700 hover:text-brand-800">
            ← Back to job postings
          </Link>
          <Card className="mt-4 p-8 text-center">
            <h1 className="text-xl font-semibold text-ink-950">We couldn&apos;t load ranked candidates</h1>
            <p className="mt-2 text-sm text-ink-600">{rankedError}</p>
            <Button variant="secondary" size="sm" className="mt-4" onClick={retryLoad}>
              Try again
            </Button>
          </Card>
        </div>
      </div>
    )
  }

  if (!job) return null

  const location = jobLocation(job)
  const meta = [workModeLabel(job.work_mode), employmentTypeLabel(job.employment_type)]
    .filter(Boolean)
  const candidates = ranked?.candidates ?? []

  return (
    <div className="min-h-screen bg-canvas pb-16">
      <main className="mx-auto max-w-6xl px-4 pt-6 sm:px-6 lg:px-8">
        <Link to="/recruiter" className="text-sm font-medium text-brand-700 hover:text-brand-800">
          ← Back to job postings
        </Link>

        <header className="mt-4 rounded-3xl border border-ink-200 bg-white p-6 shadow-sm sm:p-8">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-2xl font-bold tracking-tight text-ink-950 sm:text-3xl">
                  {job.title}
                </h1>
                <Badge tone={job.is_active ? "success" : "neutral"}>
                  {job.is_active ? "Active" : "Closed"}
                </Badge>
                {job.is_blind && <Badge tone="info">Blind review</Badge>}
              </div>
              <p className="mt-2 text-sm text-ink-600">
                {job.company || "Company not specified"}
                {location ? ` · ${location}` : ""}
                {meta.length > 0 ? ` · ${meta.join(" · ")}` : ""}
              </p>
              <p className="mt-1 text-xs text-ink-500">
                {tab === "ranked" && ranked ? `${ranked.candidate_count} ${ranked.candidate_count === 1 ? "candidate" : "candidates"} ranked` : tab === "applications" ? "Application review" : "Shortlist management"}
                {job.created_at ? ` · Posted ${formatDate(job.created_at)}` : ""}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Link
                to="/recruiter/candidates"
                className="inline-flex items-center justify-center rounded-lg border border-ink-200 bg-white px-3.5 py-2 text-sm font-medium text-ink-900 shadow-sm transition-colors hover:bg-ink-50"
              >
                Candidate directory
              </Link>
            </div>
          </div>

          <p className="mt-5 rounded-xl border border-brand-100 bg-brand-50/60 p-4 text-xs leading-5 text-ink-700">
            {SCORING_NOTE}
          </p>

          {job.is_blind && (
            <p className="mt-3 rounded-xl border border-sky-200 bg-sky-50 p-4 text-sm text-sky-900">
              Blind review is on. Names, contact details and locations are masked
              by the backend in ranked results, the shortlist and profile views.
              Edit the posting to turn blind hiring off explicitly.
            </p>
          )}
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

        <nav aria-label="Job workspace" className="mt-6 flex flex-wrap gap-2 border-b border-ink-200 pb-2">
          <Link
            to={`/recruiter/jobs/${job.id}?tab=ranked`}
            aria-current={tab === "ranked" ? "page" : undefined}
            className={`rounded-lg px-3 py-2 text-sm font-medium ${
              tab === "ranked"
                ? "bg-ink-950 text-white"
                : "text-ink-700 hover:bg-ink-100"
            }`}
          >
            Ranked candidates
          </Link>
          <Link
            to={`/recruiter/jobs/${job.id}?tab=shortlist`}
            aria-current={tab === "shortlist" ? "page" : undefined}
            className={`rounded-lg px-3 py-2 text-sm font-medium ${
              tab === "shortlist"
                ? "bg-ink-950 text-white"
                : "text-ink-700 hover:bg-ink-100"
            }`}
          >
            Shortlist
          </Link>
          <Link to={`/recruiter/jobs/${job.id}?tab=applications`} aria-current={tab === "applications" ? "page" : undefined} className={`rounded-lg px-3 py-2 text-sm font-medium ${tab === "applications" ? "bg-ink-950 text-white" : "text-ink-700 hover:bg-ink-100"}`}>Applications</Link>
        </nav>

        {tab === "applications" ? (
          <section aria-label="Applications" className="mt-6 space-y-4">{applications === null && !applicationsError ? <p role="status">Loading applications…</p> : applicationsError ? <Card role="alert" className="p-5">{applicationsError}</Card> : !applications || applications.length === 0 ? <Card className="p-8 text-center"><h2 className="text-xl font-semibold">No applications yet</h2><p className="mt-2 text-sm text-ink-600">Applications submitted with approved resume versions for this posting will appear here.</p></Card> : applications.map((application) => {
            const candidateIdentifier = application.candidate_ref || application.user_id
            return <Card key={application.id} className="space-y-3 p-5"><div className="flex flex-wrap justify-between gap-3"><div><h2 className="font-semibold">{application.candidate_name}</h2>{application.candidate_email && <p className="text-sm text-ink-600">{application.candidate_email}</p>}<p className="text-sm text-ink-600">Resume version {application.approved_resume.version_number} · {application.submitted_at ? formatDate(application.submitted_at) : "Submitted"}</p>{application.profile_sharing_enabled && <p className="mt-1 text-xs font-medium text-emerald-800">Candidate shared profile details for this job</p>}</div><Badge tone="info">{application.status.replaceAll("_", " ")}</Badge></div>{application.approved_resume.content?.redacted ? <p className="rounded-lg bg-sky-50 p-3 text-sm text-sky-900">{application.approved_resume.content.message}</p> : <div className="space-y-2">{(application.approved_resume.content?.sections || []).map((section) => <div key={section.heading}><strong className="text-sm">{section.heading}</strong>{section.items?.map((item, index) => <p key={index} className="text-sm text-ink-700">{item.text}</p>)}</div>)}</div>}<div className="flex flex-wrap gap-2"><Link className="inline-flex items-center rounded-lg border border-ink-200 px-3 py-2 text-sm font-medium text-ink-800 hover:bg-ink-50" to={`/recruiter/jobs/${job.id}/candidates/${encodeURIComponent(candidateIdentifier)}`}>Candidate details</Link>{["in_review", "interview", "rejected", "offer"].filter((status) => status !== application.status).map((status) => <Button key={status} variant="secondary" size="sm" onClick={() => changeApplicationStatus(application, status)}>Mark {status.replaceAll("_", " ")}</Button>)}</div></Card>
          })}</section>
        ) : tab === "ranked" ? (
          <section aria-label="Ranked candidates" className="mt-6">
            {candidates.length === 0 ? (
              <Card className="p-10 text-center">
                <h2 className="text-xl font-semibold text-ink-950">No candidates to rank yet</h2>
                <p className="mx-auto mt-2 max-w-xl text-sm leading-6 text-ink-600">
                  Candidate accounts appear here once they exist. Rankings are
                  computed by the backend from the posting and candidate data; this
                  page does not invent or seed candidates.
                </p>
                <Link
                  to="/recruiter/candidates"
                  className="mt-5 inline-flex items-center justify-center rounded-lg border border-ink-200 bg-white px-4 py-2.5 text-sm font-medium text-ink-900 shadow-sm hover:bg-ink-50"
                >
                  Open the candidate directory
                </Link>
              </Card>
            ) : (
              <ol className="space-y-5" aria-label="Candidates in server rank order">
                {candidates.map((candidate, index) => (
                  <li key={candidate.candidate_ref ?? candidate.user_id}>
                    <RankedCandidateCard
                      candidate={candidate}
                      rank={index + 1}
                      blind={Boolean(ranked.is_blind)}
                      jobId={job.id}
                      busy={shortlistBusyId === (candidate.candidate_ref ?? candidate.user_id)}
                      onAddToShortlist={addToShortlist}
                    />
                  </li>
                ))}
              </ol>
            )}
          </section>
        ) : (
          <section aria-label="Shortlist" className="mt-6">
            {shortlistLoading || (shortlist === null && !shortlistError) ? (
              <div className="space-y-4" aria-busy="true">
                <Skeleton className="h-56 w-full" />
                <Skeleton className="h-56 w-full" />
                <p role="status" className="sr-only">Loading the shortlist…</p>
              </div>
            ) : shortlistError ? (
              <Card className="p-8 text-center">
                <h2 className="text-lg font-semibold text-ink-950">We couldn&apos;t load the shortlist</h2>
                <p className="mt-2 text-sm text-ink-600">{shortlistError}</p>
                <Button variant="secondary" size="sm" className="mt-4" onClick={retryShortlist}>
                  Try again
                </Button>
              </Card>
            ) : !shortlist || shortlist.length === 0 ? (
              <Card className="p-10 text-center">
                <h2 className="text-xl font-semibold text-ink-950">No candidates shortlisted</h2>
                <p className="mx-auto mt-2 max-w-xl text-sm leading-6 text-ink-600">
                  Add candidates from the ranked list, then record a status and
                  note here for your own review trail.
                </p>
                <Link
                  to={`/recruiter/jobs/${job.id}?tab=ranked`}
                  className="mt-5 inline-flex items-center justify-center rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-medium text-white shadow-sm hover:bg-brand-700"
                >
                  Review ranked candidates
                </Link>
              </Card>
            ) : (
              <div className="space-y-4">
                {shortlist.map((entry) => (
                  <ShortlistEntryCard
                    key={`${entry.id}-${entry.updated_at}`}
                    entry={entry}
                    jobId={job.id}
                    blind={Boolean(job.is_blind)}
                    busy={shortlistBusyId === entry.id}
                    onSave={saveReview}
                    onRemove={removeFromShortlist}
                  />
                ))}
              </div>
            )}
          </section>
        )}
      </main>
    </div>
  )
}

// Remount the page when the route's job changes so no state (ranked
// candidates, shortlist entries, notices) leaks between postings.
function RecruiterJobWorkspace() {
  const { jobId } = useParams()

  return <RecruiterJobWorkspacePage key={jobId} jobId={jobId} />
}

export default RecruiterJobWorkspace
