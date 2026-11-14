import { useEffect, useState } from "react"
import { Link, useNavigate, useSearchParams } from "react-router-dom"
import SkillGapPanel from "../components/SkillGapPanel"
import ActivityFeed from "../components/ActivityFeed"
import Field from "../components/ui/Field"
import Select from "../components/ui/Select"
import {
  getMatchedJobs,
  getMyResumes,
  getResume,
  getOpenApplicationJobs,
  getCandidateApplications,
  saveCandidateOpportunity,
} from "../services/api"
import { formatScore, scoreBarWidth } from "../utils/scores"
import { safeExternalUrl } from "../utils/externalLinks"


function CandidateDashboard() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()

  const resumeId = searchParams.get("resume_id")


  const [resume, setResume] = useState(null)
  const [resumes, setResumes] = useState([])
  const [jobs, setJobs] = useState([])
  const [openJobs, setOpenJobs] = useState([])
  const [savedOpenJobIds, setSavedOpenJobIds] = useState([])
  const [savingOpenJobId, setSavingOpenJobId] = useState(null)
  const [discoveryLoading, setDiscoveryLoading] = useState(true)
  const [discoveryError, setDiscoveryError] = useState("")
  const [discoveryRetryKey, setDiscoveryRetryKey] = useState(0)
  const [searchQuery, setSearchQuery] = useState("")

  const [loading, setLoading] = useState(true)
  const [historyLoading, setHistoryLoading] = useState(true)
  const [error, setError] = useState("")
  const [historyError, setHistoryError] = useState("")
  const [openGapJobId, setOpenGapJobId] = useState(null)
  const [topK, setTopK] = useState(5)
  const [historyRetryKey, setHistoryRetryKey] = useState(0)
  const [dashboardRetryKey, setDashboardRetryKey] = useState(0)
  const [activity, setActivity] = useState([])
  const [activityLoading, setActivityLoading] = useState(true)
  const [activityError, setActivityError] = useState("")
  const [activityRetryKey, setActivityRetryKey] = useState(0)


  // Load active recruiter-posted opportunities independently of resume matching.
  // Candidates can save these roles before uploading or tailoring a resume.
  useEffect(() => {
    let active = true
    async function loadOpenJobs() {
      try {
        setDiscoveryLoading(true)
        setDiscoveryError("")
        const [data, savedData] = await Promise.all([
          getOpenApplicationJobs(),
          getCandidateApplications({ status: "saved" }),
        ])
        if (active) {
          setOpenJobs(Array.isArray(data) ? data : [])
          setSavedOpenJobIds((savedData || []).filter((item) => item.job_posting_id != null).map((item) => Number(item.job_posting_id)))
        }
      } catch (err) {
        if (active) setDiscoveryError(err.message || "Failed to load open opportunities.")
      } finally {
        if (active) setDiscoveryLoading(false)
      }
    }
    loadOpenJobs()
    return () => { active = false }
  }, [discoveryRetryKey])

  const handleSaveOpenJob = async (job) => {
    try {
      setSavingOpenJobId(job.job_posting_id)
      setDiscoveryError("")
      await saveCandidateOpportunity({ jobPostingId: job.job_posting_id })
      setSavedOpenJobIds((current) => current.includes(job.job_posting_id) ? current : [...current, job.job_posting_id])
    } catch (err) {
      setDiscoveryError(err.message || "Could not save this opportunity.")
    } finally {
      setSavingOpenJobId(null)
    }
  }

  const retryDiscovery = () => {
    setDiscoveryLoading(true)
    setDiscoveryRetryKey((current) => current + 1)
  }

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


  // Build a real candidate activity feed from persisted application history.
  useEffect(() => {
    let active = true
    getCandidateApplications({ limit: 50 })
      .then((applications) => {
        if (!active) return
        const labels = {
          saved: "Opportunity saved",
          applied: "Application submitted",
          submitted: "Application submitted",
          assessment: "Assessment stage",
          in_review: "Application in review",
          interview: "Interview stage",
          offer: "Offer received",
          rejected: "Application declined",
          withdrawn: "Application withdrawn",
        }
        const events = (Array.isArray(applications) ? applications : []).flatMap((application) => {
          const history = Array.isArray(application.status_history) && application.status_history.length
            ? application.status_history
            : [{ status: application.status, changed_at: application.last_activity_at || application.updated_at || application.submitted_at }]
          return history.map((event, index) => {
            const status = event?.status || application.status
            const company = application.job_company ? ` · ${application.job_company}` : ""
            return {
              id: `${application.id}-${event?.changed_at || index}`,
              title: labels[status] || "Application updated",
              description: `${application.job_title || "Saved opportunity"}${company}`,
              timestamp: event?.changed_at || application.last_activity_at || application.updated_at || application.submitted_at,
            }
          })
        }).sort((a, b) => new Date(b.timestamp || 0).getTime() - new Date(a.timestamp || 0).getTime())
        setActivity(events.slice(0, 8))
      })
      .catch((err) => {
        if (active) setActivityError(err.message || "Unable to load recent activity.")
      })
      .finally(() => { if (active) setActivityLoading(false) })
    return () => { active = false }
  }, [activityRetryKey])

  // Load selected resume + job matches
  useEffect(() => {
    async function loadDashboard() {
      if (!resumeId) {
        setResume(null)
        setJobs([])
        setSearchQuery("")
        setError("")
        setOpenGapJobId(null)
        setLoading(false)
        return
      }

      try {
        setLoading(true)
        setError("")
        setOpenGapJobId(null)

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


  const handleResumeSelect = (id) => {
    navigate(`/dashboard?resume_id=${id}`)
  }

  const retryActivity = () => {
    setActivityLoading(true)
    setActivityError("")
    setActivityRetryKey((current) => current + 1)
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
      <div className="min-h-screen bg-gray-50 px-6 py-10">
        <div className="mx-auto max-w-6xl">

          <div className="mb-8">
            <p className="text-sm font-medium text-gray-500">
              Candidate Dashboard
            </p>

            <h1 className="mt-1 text-4xl font-bold tracking-tight text-gray-950">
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
    <div className="min-h-screen bg-gray-50 px-6 py-10">

      <div className="mx-auto max-w-6xl">

        {/* Page Header */}
        <div className="mb-8">

          <p className="text-sm font-medium text-gray-500">
            CareerMatch AI
          </p>

          <h1 className="mt-1 text-4xl font-bold tracking-tight text-gray-950">
            Candidate Dashboard
          </h1>

          <p className="mt-2 text-gray-600">
            Manage your resumes and discover matching job opportunities.
          </p>

        </div>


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

            <div className="mt-6 rounded-xl border border-gray-100 bg-gray-50 p-8 text-center">

              <div className="mx-auto h-8 w-8 animate-spin rounded-full border-4 border-gray-200 border-t-gray-900" />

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
                    className={`text-left rounded-xl border p-5 transition ${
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


        <div className="mb-10">
          <ActivityFeed
            title="Recent activity"
            items={activity}
            loading={activityLoading}
            error={activityError}
            onRetry={retryActivity}
            emptyMessage="Your saved opportunities and application status changes will appear here."
          />
        </div>

        {/* Resume-independent job discovery */}
        <section className="mb-10 rounded-2xl border border-gray-200 bg-white p-6 shadow-sm">
          <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
            <div>
              <p className="text-sm font-semibold uppercase tracking-wide text-gray-500">Explore opportunities</p>
              <h2 className="mt-1 text-2xl font-bold text-gray-950">Open roles from recruiters</h2>
              <p className="mt-2 text-sm text-gray-600">Save a role now. You can prepare and approve its job-specific resume later.</p>
            </div>
            <button type="button" onClick={() => navigate("/applications")} className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-semibold text-gray-700 hover:bg-gray-50">View saved opportunities</button>
          </div>

          {discoveryError && <div role="alert" className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800"><span>{discoveryError}</span><button type="button" onClick={retryDiscovery} className="rounded-md border border-red-300 px-3 py-2 font-semibold hover:bg-red-100">Try again</button></div>}
          {discoveryLoading ? (
            <p role="status" className="mt-5 text-sm text-gray-500">Loading open roles…</p>
          ) : !discoveryError && openJobs.length === 0 ? (
            <p className="mt-5 rounded-xl bg-gray-50 p-5 text-sm text-gray-600">No active recruiter postings are available right now.</p>
          ) : !discoveryError && (
            <div className="mt-5 grid gap-4 md:grid-cols-2">
              {openJobs.map((job) => {
                const saved = savedOpenJobIds.includes(job.job_posting_id)
                return (
                  <article key={job.job_posting_id} className="rounded-xl border border-gray-200 p-5">
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <h3 className="font-semibold text-gray-950">{job.title}</h3>
                        <p className="mt-1 text-sm text-gray-600">{job.company || "Company"}{job.location ? ` · ${job.location}` : ""}</p>
                      </div>
                      <span className="shrink-0 rounded-full bg-green-50 px-2.5 py-1 text-xs font-semibold text-green-800">Open</span>
                    </div>
                    <div className="mt-3 flex flex-wrap gap-2 text-xs text-gray-600">
                      {job.work_mode && <span className="rounded-full bg-gray-100 px-2.5 py-1">{job.work_mode}</span>}
                      {job.employment_type && <span className="rounded-full bg-gray-100 px-2.5 py-1">{job.employment_type}</span>}
                    </div>
                    {job.required_skills?.length > 0 && <p className="mt-3 line-clamp-2 text-sm text-gray-600">Skills: {job.required_skills.join(", ")}</p>}
                    {job.description && <p className="mt-3 line-clamp-3 text-sm leading-6 text-gray-500">{job.description}</p>}
                    <button type="button" disabled={saved || savingOpenJobId === job.job_posting_id} onClick={() => handleSaveOpenJob(job)} className="mt-4 w-full rounded-lg bg-gray-950 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-gray-800 disabled:cursor-not-allowed disabled:bg-gray-300">
                      {saved ? "Saved to applications" : savingOpenJobId === job.job_posting_id ? "Saving…" : "Save opportunity"}
                    </button>
                  </article>
                )
              })}
            </div>
          )}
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

                <div>

                  <p className="text-sm font-semibold uppercase tracking-wide text-gray-500">
                    Resume Analysis
                  </p>

                  <h2 className="mt-2 text-2xl font-bold text-gray-950">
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
                  const externalUrl = safeExternalUrl(job.url)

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


                      {/* View Job */}
                      {externalUrl ? (
                        <a href={externalUrl} target="_blank" rel="noopener noreferrer"
                          className="mt-6 block rounded-lg bg-brand-600 px-5 py-3 text-center text-sm font-semibold text-white transition hover:bg-brand-700">
                          View original listing
                        </a>
                      ) : (
                        <p className="mt-6 rounded-lg border border-gray-200 px-4 py-3 text-center text-sm text-gray-500">External listing link unavailable</p>
                      )}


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

    </div>
  )
}


export default CandidateDashboard