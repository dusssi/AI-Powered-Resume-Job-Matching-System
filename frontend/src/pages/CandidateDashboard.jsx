import { useEffect, useState } from "react"
import { Link, useNavigate, useSearchParams } from "react-router-dom"
import SkillGapPanel from "../components/SkillGapPanel"
import JobDescriptionDialog from "../components/JobDescriptionDialog"
import Button from "../components/ui/Button"
import Field from "../components/ui/Field"
import Select from "../components/ui/Select"
import Skeleton from "../components/ui/Skeleton"
import {
  createApplication,
  getMatchedJobs,
  getMyApplications,
  getMyResumes,
  getResume,
} from "../services/api"
import { formatScore, scoreBarWidth } from "../utils/scores"


function CandidateDashboard() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()

  const resumeId = searchParams.get("resume_id")


  const [resume, setResume] = useState(null)
  const [resumes, setResumes] = useState([])
  const [jobs, setJobs] = useState([])
  const [searchQuery, setSearchQuery] = useState("")

  const [loading, setLoading] = useState(true)
  const [historyLoading, setHistoryLoading] = useState(true)
  const [error, setError] = useState("")
  const [historyError, setHistoryError] = useState("")
  const [openGapJobId, setOpenGapJobId] = useState(null)
  const [openDetailsJobId, setOpenDetailsJobId] = useState(null)
  const [applicationsByJobId, setApplicationsByJobId] = useState({})
  const [applyState, setApplyState] = useState({})
  const [topK, setTopK] = useState(5)
  const [historyRetryKey, setHistoryRetryKey] = useState(0)
  const [dashboardRetryKey, setDashboardRetryKey] = useState(0)


  // Load resume history
  useEffect(() => {
    async function loadResumeHistory() {
      try {
        setHistoryLoading(true)
        setHistoryError("")

        const data = await getMyResumes()

        setResumes(data.resumes || [])
      } catch (err) {
        // Never leave previously loaded history visible as if it were current.
        setResumes([])
        setHistoryError(
          err.message || "Failed to load resume history."
        )
      } finally {
        setHistoryLoading(false)
      }
    }

    loadResumeHistory()
  }, [historyRetryKey])


  // Load selected resume + job matches
  useEffect(() => {
    async function loadDashboard() {
      if (!resumeId) {
        setResume(null)
        setJobs([])
        setSearchQuery("")
        setError("")
        setOpenGapJobId(null)
        setOpenDetailsJobId(null)
        setLoading(false)
        return
      }

      try {
        setLoading(true)
        setError("")
        setOpenGapJobId(null)
        setOpenDetailsJobId(null)

        const [resumeData, jobsData] = await Promise.all([
          getResume(resumeId),
          getMatchedJobs(resumeId, topK),
        ])

        setResume(resumeData)
        setJobs(jobsData.matches || [])
        setSearchQuery(jobsData.search_query || "")
      } catch (err) {
        setError(
          err.message || "Failed to load dashboard data."
        )
      } finally {
        setLoading(false)
      }
    }

    loadDashboard()
  }, [resumeId, topK, dashboardRetryKey])


  // Existing applications keep an already-applied job from looking actionable.
  // This is supporting context: a failure here must not block the dashboard.
  useEffect(() => {
    if (!resumeId) return undefined

    let cancelled = false

    async function loadApplications() {
      try {
        const data = await getMyApplications()
        if (cancelled) return

        const byJobId = {}
        for (const application of data || []) {
          if (application.external_job_id) {
            byJobId[application.external_job_id] = application
          }
        }
        setApplicationsByJobId(byJobId)
      } catch {
        if (!cancelled) setApplicationsByJobId({})
      }
    }

    loadApplications()

    return () => {
      cancelled = true
    }
  }, [resumeId])


  const handleApply = async (job) => {
    const externalId = job?.external_id
    if (!externalId || !resumeId) return

    const trackedStatus = applicationsByJobId[externalId]?.status
    const alreadyTracked = Boolean(trackedStatus && trackedStatus !== "withdrawn")
    if (alreadyTracked || applyState[externalId]?.status === "pending") return

    setApplyState((current) => ({
      ...current,
      [externalId]: { status: "pending", message: "" },
    }))

    try {
      const application = await createApplication({
        external_job_id: externalId,
        resume_id: Number(resumeId),
        action: "apply",
      })

      setApplicationsByJobId((current) => ({
        ...current,
        [externalId]: application || { external_job_id: externalId, status: "submitted" },
      }))
      setApplyState((current) => ({
        ...current,
        [externalId]: { status: "applied", message: "Application submitted." },
      }))
    } catch (err) {
      const message = err?.message || "Could not submit your application."

      if (/already saved or tracked/i.test(message)) {
        // The backend already holds an application for this job.
        setApplicationsByJobId((current) => ({
          ...current,
          [externalId]: current[externalId] || {
            external_job_id: externalId,
            status: "submitted",
          },
        }))
        setApplyState((current) => ({
          ...current,
          [externalId]: {
            status: "applied",
            message: "You have already applied to this job.",
          },
        }))
        return
      }

      setApplyState((current) => ({
        ...current,
        [externalId]: { status: "error", message },
      }))
    }
  }


  const handleResumeSelect = (id) => {
    navigate(`/dashboard?resume_id=${id}`)
  }

  const retryHistory = () => {
    setHistoryLoading(true)
    setHistoryError("")
    setHistoryRetryKey((current) => current + 1)
  }

  const retryDashboard = () => {
    setLoading(true)
    setError("")
    setDashboardRetryKey((current) => current + 1)
  }


  const formatUploadDate = (date) => {
    if (!date) {
      return "Date unavailable"
    }

    const parsedDate = new Date(date)

    if (Number.isNaN(parsedDate.getTime())) {
      return "Date unavailable"
    }

    return parsedDate.toLocaleDateString(
      undefined,
      {
        day: "numeric",
        month: "short",
        year: "numeric",
      }
    )
  }


  if (loading && resumeId) {
    return (
      <div className="min-h-screen bg-gray-50 px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
        <div className="mx-auto max-w-6xl">

          <div className="mb-8">
            <p className="text-sm font-medium text-gray-500">
              Candidate Dashboard
            </p>

            <h1 className="mt-1 text-3xl font-bold tracking-tight text-gray-950 sm:text-4xl">
              Your Dashboard
            </h1>

            <p className="mt-2 text-gray-600">
              AI-powered resume analysis and live job matching.
            </p>
          </div>


          <div className="flex min-h-[400px] items-center justify-center rounded-2xl border border-gray-200 bg-white shadow-sm">

            <div className="text-center">

              <div className="mx-auto h-10 w-10 animate-spin rounded-full border-4 border-gray-200 border-t-gray-900" />

              <h2 className="mt-6 text-2xl font-bold text-gray-900">
                Analyzing your resume
              </h2>

              <p className="mt-2 text-gray-500">
                Extracting skills and finding the best live jobs.
              </p>

            </div>

          </div>

        </div>
      </div>
    )
  }


  return (
    <div className="min-h-screen bg-gray-50 px-4 py-8 sm:px-6 sm:py-10 lg:px-8">

      <div className="mx-auto max-w-6xl">

        {/* Page Header */}
        <div className="mb-8">

          <p className="text-sm font-medium text-gray-500">
            CareerMatch AI
          </p>

          <h1 className="mt-1 text-3xl font-bold tracking-tight text-gray-950 sm:text-4xl">
            Candidate Dashboard
          </h1>

          <p className="mt-2 text-gray-600">
            Manage your resumes and discover matching job opportunities.
          </p>

        </div>


        <section aria-label="Career workspace" className="mb-8 grid gap-4 sm:grid-cols-3">
          {[
            ["/profile", "01 · Your foundation", "Build your candidate profile", "Record the experience and skills that support your recommendations."],
            ["/learning", "02 · Your development", "Close the skill gaps", "Compare course and certificate costs, then track your learning."],
            ["/resume-ai", "03 · Your next application", "Tailor with evidence", "Review AI suggestions and approve a resume you can stand behind."],
          ].map(([to, eyebrow, title, description]) => <Link key={to} to={to} className="product-card rounded-2xl border border-brand-100 bg-white p-5 shadow-card transition-colors hover:bg-brand-50">
            <p className="text-xs font-semibold uppercase tracking-wide text-brand-700">{eyebrow}</p>
            <h2 className="mt-3 text-lg font-semibold text-ink-950">{title} <span aria-hidden="true">↗</span></h2>
            <p className="mt-2 text-sm leading-6 text-ink-600">{description}</p>
          </Link>)}
        </section>

        {/* Resume History */}
        <section className="mb-10 rounded-2xl border border-gray-200 bg-white p-6 shadow-sm">

          <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">

            <div>

              <p className="text-sm font-semibold uppercase tracking-wide text-gray-500">
                Resume History
              </p>

              <h2 className="mt-1 text-2xl font-bold text-gray-950">
                Your Uploaded Resumes
              </h2>

              <p className="mt-2 text-gray-600">
                Select a resume to view its AI analysis and job matches.
              </p>

            </div>


            <div className="rounded-xl bg-gray-950 px-5 py-3 text-white">

              <p className="text-xs font-medium uppercase tracking-wide text-gray-400">
                Total Resumes
              </p>

              <p className="mt-1 text-2xl font-bold">
                {resumes.length}
              </p>

            </div>

          </div>


          {/* History Error */}
          {historyError && (
            <div role="alert" className="mt-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
              <span>{historyError}</span>
              <button type="button" onClick={retryHistory} className="rounded-md border border-red-300 px-3 py-2 font-semibold hover:bg-red-100">Try again</button>
            </div>
          )}


          {/* History Loading */}
          {historyLoading ? (

            <div role="status" className="mt-6 rounded-xl border border-gray-100 bg-gray-50 p-6">
              <div className="grid gap-3 sm:grid-cols-3"><Skeleton className="h-24" /><Skeleton className="h-24" /><Skeleton className="h-24" /></div>

              <p className="mt-4 text-sm text-gray-500">
                Loading your resumes...
              </p>

            </div>

          ) : !historyError && resumes.length === 0 ? (

            <div className="mt-6 rounded-xl border border-dashed border-gray-300 bg-gray-50 p-10 text-center">

              <h3 className="text-lg font-semibold text-gray-900">
                No resumes uploaded yet
              </h3>

              <p className="mt-2 text-sm text-gray-500">
                Upload your first resume to start finding matching jobs.
              </p>

              <button
                type="button"
                onClick={() => navigate("/upload-resume")}
                className="mt-5 rounded-xl bg-gray-950 px-5 py-3 text-sm font-semibold text-white transition hover:bg-gray-800"
              >
                Upload Resume
              </button>

            </div>

          ) : resumes.length > 0 ? (

            <div className="mt-6 grid gap-4 md:grid-cols-2">

              {resumes.map((item) => {

                const isSelected =
                  String(item.resume_id) === String(resumeId)


                return (
                  <button
                    key={item.resume_id}
                    type="button"
                    onClick={() =>
                      handleResumeSelect(item.resume_id)
                    }
                    className={`w-full min-w-0 text-left rounded-xl border p-5 transition ${
                      isSelected
                        ? "border-gray-950 bg-gray-50 shadow-sm"
                        : "border-gray-200 bg-white hover:border-gray-400 hover:shadow-sm"
                    }`}
                  >

                    <div className="flex items-start justify-between gap-4">

                      <div className="min-w-0">

                        <p className="text-xs font-semibold uppercase tracking-wide text-gray-500">
                          Resume #{item.resume_id}
                        </p>

                        <h3 className="mt-2 truncate text-lg font-bold text-gray-950">
                          {item.filename}
                        </h3>

                      </div>


                      {isSelected && (
                        <span className="shrink-0 rounded-full bg-gray-950 px-3 py-1 text-xs font-semibold text-white">
                          Selected
                        </span>
                      )}

                    </div>


                    <div className="mt-5 flex flex-wrap gap-4 text-sm text-gray-500">

                      <span>
                        {item.skills?.length || 0} skills
                      </span>

                      <span>
                        {item.extracted_characters?.toLocaleString() || 0} characters
                      </span>

                      <span>
                        {formatUploadDate(item.uploaded_at)}
                      </span>

                    </div>


                    {item.skills?.length > 0 && (
                      <div className="mt-4 flex flex-wrap gap-2">

                        {item.skills
                          .slice(0, 5)
                          .map((skill) => (
                            <span
                              key={skill}
                              className="rounded-full border border-gray-200 bg-white px-3 py-1 text-xs font-medium text-gray-700"
                            >
                              {skill}
                            </span>
                          ))}

                        {item.skills.length > 5 && (
                          <span className="rounded-full border border-gray-200 bg-white px-3 py-1 text-xs font-medium text-gray-500">
                            +{item.skills.length - 5} more
                          </span>
                        )}

                      </div>
                    )}

                  </button>
                )
              })}

            </div>

          ) : null}

        </section>


        {/* No Resume Selected */}
        {!resumeId && resumes.length > 0 && (
          <section className="rounded-2xl border border-gray-200 bg-white p-12 text-center shadow-sm">

            <div className="mx-auto max-w-xl">

              <p className="text-sm font-semibold uppercase tracking-wide text-gray-500">
                Select a Resume
              </p>

              <h2 className="mt-2 text-2xl font-bold text-gray-950">
                Choose a resume to see your matches
              </h2>

              <p className="mt-3 text-gray-600">
                Select one of your uploaded resumes above to view
                detected skills and AI-powered job recommendations.
              </p>

            </div>

          </section>
        )}


        {/* Dashboard Error */}
        {error && resumeId && (
          <div role="alert" className="rounded-2xl border border-red-200 bg-white p-8 shadow-sm">

            <p className="text-sm font-semibold uppercase tracking-wide text-red-600">
              Dashboard Error
            </p>

            <h2 className="mt-2 text-2xl font-bold text-gray-900">
              We couldn't load your dashboard
            </h2>

            <p className="mt-3 text-gray-600">{error}</p>
            <button type="button" onClick={retryDashboard} className="mt-5 rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700">Try again</button>
          </div>
        )}


        {/* Selected Resume Dashboard */}
        {resume && resumeId && !error && (
          <>

            {/* Resume Analysis */}
            <section className="mb-10 rounded-2xl border border-gray-200 bg-white p-6 shadow-sm">

              <div className="flex flex-col justify-between gap-5 md:flex-row md:items-start">

                <div className="min-w-0">

                  <p className="text-sm font-semibold uppercase tracking-wide text-gray-500">
                    Resume Analysis
                  </p>

                  {/* Uploaded filenames are single long tokens, so they must be
                      allowed to break instead of widening the card. */}
                  <h2 className="mt-2 break-words text-2xl font-bold text-gray-950">
                    {resume.filename || "Resume"}
                  </h2>

                  <p className="mt-2 text-sm text-gray-500">
                    {resume.extracted_characters?.toLocaleString() || 0}{" "}
                    characters analyzed
                  </p>

                </div>


                <div className="rounded-xl bg-gray-950 px-5 py-4 text-white">

                  <p className="text-xs font-medium uppercase tracking-wide text-gray-400">
                    Skills Detected
                  </p>

                  <p className="mt-1 text-3xl font-bold">
                    {resume.skills?.length || 0}
                  </p>

                </div>

              </div>


              {/* Skills */}
              <div className="mt-7 border-t border-gray-100 pt-6">

                <p className="text-sm font-semibold text-gray-900">
                  Detected Skills
                </p>

                <div className="mt-3 flex flex-wrap gap-2">

                  {resume.skills?.length > 0 ? (

                    resume.skills.map((skill) => (
                      <span
                        key={skill}
                        className="rounded-full border border-gray-200 bg-gray-50 px-3 py-1.5 text-sm font-medium text-gray-700"
                      >
                        {skill}
                      </span>
                    ))

                  ) : (

                    <span className="text-sm text-gray-500">
                      No technical skills detected.
                    </span>

                  )}

                </div>

              </div>

              <p className="mt-6 text-xs leading-5 text-gray-500">
                CareerMatch AI detects technical skills from your
                resume text. Education, experience and other
                sections are not structurally parsed from the
                PDF — add them in your profile to include them.
              </p>

            </section>


            {/* Job Matching Header */}
            <div className="mb-6">

              <div className="flex flex-col justify-between gap-4 md:flex-row md:items-end">

                <div>

                  <p className="text-sm font-medium text-gray-500">
                    AI Job Matching
                  </p>

                  <h2 className="mt-1 text-3xl font-bold tracking-tight text-gray-950">
                    Your Job Matches
                  </h2>

                  <p className="mt-2 text-gray-600">
                    Live jobs ranked using semantic similarity and skill compatibility.
                  </p>

                </div>


                <div className="flex flex-wrap items-end gap-3">
                  <div className="rounded-xl border border-gray-200 bg-white px-5 py-3 shadow-sm">

                    <p className="text-xs font-medium uppercase tracking-wide text-gray-500">
                      Live Matches
                    </p>

                    <p className="mt-1 text-2xl font-bold text-gray-950">
                      {jobs.length}
                    </p>

                  </div>

                  <Field label="Results to show">
                    <Select
                      value={String(topK)}
                      onChange={(event) =>
                        setTopK(Number(event.target.value))
                      }
                      className="w-auto"
                    >
                      <option value="5">Top 5</option>
                      <option value="10">Top 10</option>
                      <option value="15">Top 15</option>
                      <option value="20">Top 20</option>
                    </Select>
                  </Field>
                </div>

              </div>


              {searchQuery && (
                <div className="mt-5 flex flex-wrap items-center gap-2">

                  <span className="text-sm text-gray-500">
                    Search role:
                  </span>

                  <span className="rounded-full bg-gray-900 px-4 py-2 text-sm font-semibold text-white">
                    {searchQuery}
                  </span>

                </div>
              )}

            </div>


            {/* Jobs */}
            {jobs.length === 0 ? (

              <div className="rounded-2xl border border-gray-200 bg-white p-12 text-center shadow-sm">

                <h2 className="text-xl font-semibold text-gray-900">
                  No matching jobs found
                </h2>

                <p className="mt-2 text-gray-500">
                  Try uploading a resume with more relevant technical skills.
                </p>

              </div>

            ) : (

              <div className="overflow-hidden rounded-xl border border-gray-200 bg-white divide-y divide-gray-200">

                {jobs.map((job) => {

                  const matchPercentage = formatScore(job.hybrid_score)
                  const semanticPercentage = formatScore(job.semantic_score)
                  const skillPercentage = formatScore(job.skill_match)
                  const trackedStatus = applicationsByJobId[job.external_id]?.status
                  const applied = Boolean(
                    trackedStatus
                    && trackedStatus !== "saved"
                    && trackedStatus !== "withdrawn"
                  )
                  const saved = trackedStatus === "saved"
                  const applyEntry = applyState[job.external_id]
                  const applying = applyEntry?.status === "pending"
                  const summary = job.description_summary || ""

                  return (
                    <article
                      key={job.external_id}
                      className="min-w-0 p-5 transition-colors hover:bg-gray-50 sm:p-6"
                    >

                      {/* Job Header */}
                      <div className="flex items-start justify-between gap-5">

                        <div className="min-w-0">

                          <h3 className="text-xl font-bold leading-tight text-gray-950">
                            <Link
                              to={`/jobs/${job.external_id}?resume_id=${resumeId}`}
                              className="transition hover:text-brand-700 hover:underline"
                            >
                              {job.title}
                            </Link>
                          </h3>

                          <p className="mt-2 font-medium text-gray-700">
                            {job.company || "Company not specified"}
                          </p>

                          <p className="mt-1 text-sm text-gray-500">
                            {job.location || "Location not specified"}
                          </p>

                        </div>


                        {/* Match */}
                        <div className="shrink-0 rounded-2xl bg-gray-950 px-4 py-3 text-center text-white">

                          <p className="text-2xl font-bold leading-none">
                            {matchPercentage}
                          </p>

                          <p className="mt-1 text-xs text-gray-400">
                            Match
                          </p>

                        </div>

                      </div>


                      <div className="my-6 border-t border-gray-100" />


                      {/* Semantic Match */}
                      <div>

                        <div className="mb-2 flex items-center justify-between">

                          <span className="text-sm font-medium text-gray-600">
                            Semantic Match
                          </span>

                          <span className="text-sm font-bold text-gray-900">
                            {semanticPercentage}
                          </span>

                        </div>

                        <div className="h-2 overflow-hidden rounded-full bg-gray-100">

                          <div
                            className="h-full rounded-full bg-gray-900 transition-all"
                            style={{
                              width: scoreBarWidth(job.semantic_score),
                            }}
                          />

                        </div>

                      </div>


                      {/* Skill Match */}
                      <div className="mt-5">

                        <div className="mb-2 flex items-center justify-between">

                          <span className="text-sm font-medium text-gray-600">
                            Skill Match
                          </span>

                          <span className="text-sm font-bold text-gray-900">
                            {skillPercentage}
                          </span>

                        </div>

                        <div className="h-2 overflow-hidden rounded-full bg-gray-100">

                          <div
                            className="h-full rounded-full bg-gray-500 transition-all"
                            style={{
                              width: scoreBarWidth(job.skill_match),
                            }}
                          />

                        </div>

                      </div>


                      {/* Matched Skills */}
                      <div className="mt-6">

                        <p className="text-sm font-semibold text-gray-900">
                          Matched Skills
                        </p>

                        <div className="mt-3 flex flex-wrap gap-2">

                          {job.matched_skills?.length > 0 ? (

                            job.matched_skills.map((skill) => (
                              <span
                                key={skill}
                                className="rounded-full border border-gray-200 bg-gray-50 px-3 py-1.5 text-xs font-medium text-gray-700"
                              >
                                {skill}
                              </span>
                            ))

                          ) : (

                            <span className="text-sm text-gray-400">
                              No direct skills detected
                            </span>

                          )}

                        </div>

                      </div>


                      {/* Provider summary + primary actions */}
                      <div className="mt-6 border-t border-gray-100 pt-5">

                        <div className="flex items-center justify-between gap-3">
                          <p className="text-sm font-semibold text-gray-900">
                            Job summary
                          </p>
                          {saved && (
                            <span className="rounded-full border border-gray-200 bg-gray-50 px-2.5 py-1 text-xs font-medium text-gray-600">
                              Saved
                            </span>
                          )}
                          {applied && (
                            <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-700">
                              Applied
                            </span>
                          )}
                        </div>

                        {summary ? (
                          <>
                            <p className="mt-2 line-clamp-3 text-sm leading-6 text-gray-600">
                              {summary}
                            </p>
                            <p className="mt-1 text-xs text-gray-500">
                              {job.description_is_excerpt
                                ? "Provider excerpt of the advert"
                                : "Provider summary"}
                            </p>
                          </>
                        ) : (
                          <p className="mt-2 text-sm text-gray-500">
                            No summary was returned for this job.
                          </p>
                        )}

                        <div className="mt-5 flex flex-col gap-2 sm:flex-row">

                          <Button
                            variant="primary"
                            className="sm:flex-1"
                            onClick={() => handleApply(job)}
                            loading={applying}
                            disabled={applied}
                          >
                            {applied ? "Applied" : applying ? "Submitting" : "Apply Now"}
                          </Button>

                          <Button
                            variant="secondary"
                            className="sm:flex-1"
                            onClick={() => setOpenDetailsJobId(job.external_id)}
                            aria-haspopup="dialog"
                          >
                            Full job description
                          </Button>

                        </div>

                        {applyEntry?.message && (
                          <p
                            role={applyEntry.status === "error" ? "alert" : "status"}
                            className={
                              applyEntry.status === "error"
                                ? "mt-3 text-sm font-medium text-rose-700"
                                : "mt-3 text-sm font-medium text-emerald-700"
                            }
                          >
                            {applyEntry.message}
                          </p>
                        )}

                      </div>


                      {/* Skill Gap (Phase 4) */}
                      <button
                        type="button"
                        onClick={() =>
                          setOpenGapJobId((current) =>
                            current === job.external_id ? null : job.external_id
                          )
                        }
                        aria-expanded={openGapJobId === job.external_id}
                        aria-controls={`skill-gap-panel-${job.external_id}`}
                        className="mt-3 block w-full rounded-xl border border-gray-300 px-5 py-3 text-center text-sm font-semibold text-gray-900 transition hover:border-gray-950 hover:bg-gray-50"
                      >
                        {openGapJobId === job.external_id
                          ? "Hide skill gap analysis"
                          : "Skill gap analysis"}
                      </button>


                      {openGapJobId === job.external_id && (
                        <div className="mt-3">
                          <SkillGapPanel job={job} resumeId={resumeId} />
                        </div>
                      )}

                    </article>
                  )
                })}

              </div>

            )}

          </>
        )}

      </div>

      {openDetailsJobId && (
        <JobDescriptionDialog
          open
          job={jobs.find((job) => job.external_id === openDetailsJobId) || null}
          resumeId={resumeId}
          onClose={() => setOpenDetailsJobId(null)}
          onApply={handleApply}
          applyState={applyState[openDetailsJobId]}
        />
      )}

    </div>
  )
}


export default CandidateDashboard
