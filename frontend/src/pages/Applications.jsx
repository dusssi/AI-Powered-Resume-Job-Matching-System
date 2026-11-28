import { useCallback, useEffect, useMemo, useState } from "react"
import { Link } from "react-router-dom"

import Button from "../components/ui/Button"
import Card from "../components/ui/Card"
import {
  createApplication,
  getAvailableJobDetails,
  getAvailableJobs,
  getCurrentUser,
  getMyApplications,
  getMyResumes,
  getResumeReview,
  listResumeVersions,
  previewOriginalResume,
  previewVersionPdf,
  updateMyApplication,
} from "../services/api"
import { getProfile, isMissingProfileError } from "../services/profileService"

const EXPERIENCE_LEVELS = ["student", "entry", "junior", "mid", "senior", "lead", "executive"]
const WORK_MODES = ["remote", "hybrid", "onsite"]
const EMPLOYMENT_TYPES = ["full_time", "part_time", "contract", "internship", "freelance", "volunteer"]

function safeHttpUrl(value) {
  if (!value) return ""
  try {
    const url = new URL(value)
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : ""
  } catch {
    return ""
  }
}

function label(value) {
  return String(value || "").replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase())
}

function formatDeadline(value) {
  if (!value) return "No deadline provided"
  const date = new Date(`${value}T00:00:00`)
  return Number.isNaN(date.getTime()) ? "Deadline unavailable" : `Apply by ${date.toLocaleDateString()}`
}

function formatSalary(details = {}) {
  const { salary_min: minimum, salary_max: maximum, salary_currency: currency } = details
  if (minimum == null && maximum == null) return "Compensation not provided"
  const range = minimum != null && maximum != null
    ? `${Number(minimum).toLocaleString()}–${Number(maximum).toLocaleString()}`
    : `${Number(minimum ?? maximum).toLocaleString()}`
  return currency ? `${currency} ${range}` : `${range} (currency not provided)`
}

function ApplicationStatus({ status }) {
  return (
    <span className="inline-flex rounded-full bg-brand-50 px-3 py-1 text-xs font-semibold capitalize text-brand-800">
      {label(status)}
    </span>
  )
}

function Applications() {
  const [applications, setApplications] = useState([])
  const [jobs, setJobs] = useState([])
  const [totalJobs, setTotalJobs] = useState(0)
  const [page, setPage] = useState(1)
  const [pageSize] = useState(12)
  const [filters, setFilters] = useState({
    q: "", location: "", work_mode: "", employment_type: "",
    experience_level: "", skill: "", sort: "recent",
  })
  const [appliedFilters, setAppliedFilters] = useState(filters)
  const [currentUser, setCurrentUser] = useState(null)
  const [profile, setProfile] = useState(null)
  const [selectedJobId, setSelectedJobId] = useState(null)
  const [selectedJob, setSelectedJob] = useState(null)
  const [loading, setLoading] = useState(true)
  const [jobLoading, setJobLoading] = useState(false)
  const [jobError, setJobError] = useState("")
  const [profileError, setProfileError] = useState("")
  const [error, setError] = useState("")
  const [busyKey, setBusyKey] = useState("")
  const [applicationStep, setApplicationStep] = useState(0)
  const [resumeOptions, setResumeOptions] = useState([])
  const [selectedResume, setSelectedResume] = useState("")
  const [resumePreview, setResumePreview] = useState(null)
  const [resumeLoading, setResumeLoading] = useState(false)
  const [resumeError, setResumeError] = useState("")
  const [coverLetter, setCoverLetter] = useState("")
  const [confirmSubmission, setConfirmSubmission] = useState(false)
  const [showApplicationForm, setShowApplicationForm] = useState(false)

  const trackedByPosting = useMemo(() => new Map(
    applications
      .filter((application) => application.job_posting_id)
      .map((application) => [application.job_posting_id, application])
  ), [applications])

  const loadData = useCallback(async (nextPage = page) => {
    setLoading(true)
    const [applicationResult, jobResult, userResult, profileResult] = await Promise.allSettled([
      getMyApplications(),
      getAvailableJobs({ ...appliedFilters, page: nextPage, page_size: pageSize }),
      getCurrentUser(),
      getProfile(),
    ])
    if (applicationResult.status === "fulfilled") {
      setApplications(applicationResult.value || [])
      setError("")
    } else {
      setError(applicationResult.reason?.message || "Unable to load your applications.")
    }
    if (jobResult.status === "fulfilled") {
      setJobs(jobResult.value?.items || [])
      setTotalJobs(jobResult.value?.total || 0)
      setJobError("")
    } else {
      setJobError(jobResult.reason?.message || "Unable to load available jobs.")
    }
    if (userResult.status === "fulfilled") setCurrentUser(userResult.value)
    else setProfileError(userResult.reason?.message || "Unable to load your account details.")
    if (profileResult.status === "fulfilled") {
      setProfile(profileResult.value)
      setProfileError("")
    } else if (isMissingProfileError(profileResult.reason)) {
      setProfile(null)
      setProfileError("")
    } else {
      setProfileError(profileResult.reason?.message || "Unable to load your candidate profile.")
    }
    setLoading(false)
  }, [appliedFilters, page, pageSize])

  useEffect(() => {
    let active = true
    Promise.allSettled([
      getMyApplications(),
      getAvailableJobs({ ...appliedFilters, page, page_size: pageSize }),
      getCurrentUser(),
      getProfile(),
    ]).then(([applicationResult, jobResult, userResult, profileResult]) => {
      if (!active) return
      if (applicationResult.status === "fulfilled") setApplications(applicationResult.value || [])
      else setError(applicationResult.reason?.message || "Unable to load your applications.")
      if (jobResult.status === "fulfilled") {
        setJobs(jobResult.value?.items || [])
        setTotalJobs(jobResult.value?.total || 0)
      } else setJobError(jobResult.reason?.message || "Unable to load available jobs.")
      if (userResult.status === "fulfilled") setCurrentUser(userResult.value)
      else setProfileError(userResult.reason?.message || "Unable to load your account details.")
      if (profileResult.status === "fulfilled") setProfile(profileResult.value)
      else if (!isMissingProfileError(profileResult.reason)) {
        setProfileError(profileResult.reason?.message || "Unable to load your candidate profile.")
      }
      setLoading(false)
    })
    return () => { active = false }
  }, [appliedFilters, page, pageSize])

  useEffect(() => {
    if (!selectedJobId) {
      return undefined
    }
    let active = true
    getAvailableJobDetails(selectedJobId)
      .then((job) => { if (active) setSelectedJob(job) })
      .catch((requestError) => {
        if (active) setJobError(requestError?.message || "Unable to load this job description.")
      })
      .finally(() => { if (active) setJobLoading(false) })
    return () => { active = false }
  }, [selectedJobId])

  useEffect(() => () => {
    if (resumePreview?.url) URL.revokeObjectURL(resumePreview.url)
  }, [resumePreview])

  async function refreshData() {
    await loadData(page)
  }

  async function saveJob(job) {
    setBusyKey(`save-${job.id}`)
    setError("")
    try {
      await createApplication({ job_posting_id: job.id, action: "save" })
      await refreshData()
      setSelectedJobId(job.id)
    } catch (requestError) {
      setError(requestError?.message || "Unable to save this job.")
    } finally {
      setBusyKey("")
    }
  }

  async function startApplication(job) {
    setSelectedJobId(job.id)
    setShowApplicationForm(true)
    setApplicationStep(0)
    setResumeOptions([])
    setSelectedResume("")
    setCoverLetter("")
    setConfirmSubmission(false)
    setResumePreview(null)
    setResumeError("")
    setError("")
    setResumeLoading(true)
    try {
      const resumeResult = await getMyResumes()
      const sources = resumeResult?.resumes || []
      const optionResults = await Promise.allSettled(
        sources.map(async (source) => ({
          source,
          versions: await listResumeVersions(source.resume_id),
        }))
      )
      const options = []
      for (let index = 0; index < sources.length; index += 1) {
        const source = sources[index]
        options.push({
          value: `source:${source.resume_id}`,
          resumeId: source.resume_id,
          name: `Original — ${source.filename}`,
          type: "original",
        })
        const result = optionResults[index]
        if (result.status === "fulfilled") {
          result.value.versions
            .filter((version) => version.approval_status === "approved" && version.review_confirmed)
            .forEach((version) => options.push({
              value: `version:${version.id}`,
              resumeId: source.resume_id,
              versionId: version.id,
              name: `Approved version — ${version.variant_name} (v${version.version_number})`,
              type: "version",
            }))
        } else {
          setResumeError(result.reason?.message || "Some approved resume versions could not be loaded.")
        }
      }
      setResumeOptions(options)
      if (options.length) setSelectedResume(options[0].value)
      if (!sources.length) {
        setResumeError("Upload a resume or create and approve a Resume AI Lab version before applying.")
      }
    } catch (requestError) {
      setResumeError(requestError?.message || "Unable to load your resumes.")
    } finally {
      setResumeLoading(false)
    }
  }

  async function previewSelectedResume() {
    const option = resumeOptions.find((item) => item.value === selectedResume)
    if (!option) return
    setResumeLoading(true)
    setResumeError("")
    if (resumePreview?.url) URL.revokeObjectURL(resumePreview.url)
    setResumePreview(null)
    try {
      if (option.type === "version") {
        const preview = await previewVersionPdf(option.versionId)
        setResumePreview({
          kind: "pdf",
          url: URL.createObjectURL(preview.blob),
          filename: `${option.name}.pdf`,
        })
      } else {
        const [review, file] = await Promise.all([
          getResumeReview(option.resumeId),
          previewOriginalResume(option.resumeId),
        ])
        setResumePreview({
          kind: file.blob.type === "application/pdf" ? "pdf" : "document",
          url: URL.createObjectURL(file.blob),
          filename: review.filename,
          text: review.extracted_text || "No readable text was extracted from this resume.",
        })
      }
    } catch (requestError) {
      setResumeError(requestError?.message || "Unable to preview this resume.")
    } finally {
      setResumeLoading(false)
    }
  }

  async function submitApplication() {
    const option = resumeOptions.find((item) => item.value === selectedResume)
    if (!selectedJob || !option || !confirmSubmission) return
    setBusyKey(`apply-${selectedJob.id}`)
    setError("")
    try {
      await createApplication({
        job_posting_id: selectedJob.id,
        resume_id: option.resumeId,
        ...(option.versionId ? { resume_version_id: option.versionId } : {}),
        notes: coverLetter.trim(),
        action: "apply",
      })
      setShowApplicationForm(false)
      setConfirmSubmission(false)
      await refreshData()
      setSelectedJobId(selectedJob.id)
    } catch (requestError) {
      setError(requestError?.message || "Unable to submit your application. Review the selected resume and try again.")
    } finally {
      setBusyKey("")
    }
  }

  async function withdraw(application) {
    setBusyKey(`withdraw-${application.id}`)
    setError("")
    try {
      await updateMyApplication(application.id, { status: "withdrawn" })
      await refreshData()
    } catch (requestError) {
      setError(requestError?.message || "Unable to withdraw this application.")
    } finally {
      setBusyKey("")
    }
  }

  function applyFilters(event) {
    event.preventDefault()
    setPage(1)
    setAppliedFilters({ ...filters })
  }

  function selectJob(job) {
    setSelectedJob(null)
    setJobLoading(true)
    setJobError("")
    setSelectedJobId(job.id)
    setShowApplicationForm(false)
    setError("")
  }

  const selectedResumeOption = resumeOptions.find((item) => item.value === selectedResume)
  const totalPages = Math.max(1, Math.ceil(totalJobs / pageSize))
  const existingApplication = selectedJob ? trackedByPosting.get(selectedJob.id) : null
  const canSubmit = Boolean(
    selectedJob?.is_active &&
    !selectedJob?.is_expired &&
    selectedResumeOption &&
    resumePreview &&
    confirmSubmission
  )

  return (
    <main className="min-h-screen bg-canvas px-4 py-8 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-7xl">
        <header className="mb-7 rounded-3xl border border-brand-200 bg-gradient-to-br from-brand-50 via-white to-white p-6 shadow-sm sm:p-8">
          <p className="text-sm font-semibold uppercase tracking-wide text-brand-700">Candidate workspace</p>
          <div className="mt-2 flex flex-wrap items-end justify-between gap-4">
            <div>
              <h1 className="text-3xl font-bold tracking-tight text-ink-950">Find your next role</h1>
              <p className="mt-2 max-w-2xl text-sm leading-6 text-ink-600">
                Compare complete job requirements, tailor an approved resume if you choose, and review every detail before submitting.
              </p>
            </div>
            <Link to="/resume-ai" className="rounded-lg border border-brand-300 bg-white px-4 py-2 text-sm font-semibold text-brand-800 hover:bg-brand-50">
              Open Resume AI Lab
            </Link>
          </div>
        </header>

        {error && <p role="alert" className="mb-5 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">{error}</p>}

        <Card className="mb-6 p-4 sm:p-5">
          <form onSubmit={applyFilters} className="grid gap-3 md:grid-cols-2 lg:grid-cols-4">
            <label className="text-sm font-medium text-ink-800">
              Search jobs
              <input value={filters.q} onChange={(event) => setFilters({ ...filters, q: event.target.value })} placeholder="Title, company, keywords" className="mt-1 w-full rounded-lg border border-ink-300 bg-white px-3 py-2 font-normal" />
            </label>
            <label className="text-sm font-medium text-ink-800">
              Location
              <input value={filters.location} onChange={(event) => setFilters({ ...filters, location: event.target.value })} placeholder="Any location" className="mt-1 w-full rounded-lg border border-ink-300 bg-white px-3 py-2 font-normal" />
            </label>
            <label className="text-sm font-medium text-ink-800">
              Skill
              <input value={filters.skill} onChange={(event) => setFilters({ ...filters, skill: event.target.value })} placeholder="Required or preferred skill" className="mt-1 w-full rounded-lg border border-ink-300 bg-white px-3 py-2 font-normal" />
            </label>
            <label className="text-sm font-medium text-ink-800">
              Work mode
              <select value={filters.work_mode} onChange={(event) => setFilters({ ...filters, work_mode: event.target.value })} className="mt-1 w-full rounded-lg border border-ink-300 bg-white px-3 py-2 font-normal">
                <option value="">All work modes</option>
                {WORK_MODES.map((value) => <option key={value} value={value}>{label(value)}</option>)}
              </select>
            </label>
            <label className="text-sm font-medium text-ink-800">
              Employment type
              <select value={filters.employment_type} onChange={(event) => setFilters({ ...filters, employment_type: event.target.value })} className="mt-1 w-full rounded-lg border border-ink-300 bg-white px-3 py-2 font-normal">
                <option value="">All employment types</option>
                {EMPLOYMENT_TYPES.map((value) => <option key={value} value={value}>{label(value)}</option>)}
              </select>
            </label>
            <label className="text-sm font-medium text-ink-800">
              Experience level
              <select value={filters.experience_level} onChange={(event) => setFilters({ ...filters, experience_level: event.target.value })} className="mt-1 w-full rounded-lg border border-ink-300 bg-white px-3 py-2 font-normal">
                <option value="">All experience levels</option>
                {EXPERIENCE_LEVELS.map((value) => <option key={value} value={value}>{label(value)}</option>)}
              </select>
            </label>
            <label className="text-sm font-medium text-ink-800">
              Sort by
              <select value={filters.sort} onChange={(event) => setFilters({ ...filters, sort: event.target.value })} className="mt-1 w-full rounded-lg border border-ink-300 bg-white px-3 py-2 font-normal">
                <option value="recent">Recently posted</option>
                <option value="relevance">Search relevance</option>
                <option value="salary_high">Salary: high to low</option>
                <option value="deadline">Closing soon</option>
              </select>
            </label>
            <div className="flex items-end gap-2">
              <Button type="submit">Search jobs</Button>
              <Button type="button" variant="secondary" onClick={() => {
                const reset = { q: "", location: "", work_mode: "", employment_type: "", experience_level: "", skill: "", sort: "recent" }
                setFilters(reset)
                setPage(1)
                setAppliedFilters(reset)
              }}>Clear</Button>
            </div>
          </form>
        </Card>

        <div className="grid min-w-0 gap-6 lg:grid-cols-[minmax(19rem,0.82fr)_minmax(0,1.18fr)]">
          <section aria-labelledby="job-results-heading" className="min-w-0">
            <div className="mb-3 flex items-center justify-between gap-3">
              <h2 id="job-results-heading" className="text-lg font-semibold text-ink-950">Open roles</h2>
              <span className="text-sm text-ink-500">{totalJobs} result{totalJobs === 1 ? "" : "s"}</span>
            </div>
            {jobError && <p role="alert" className="mb-3 rounded-lg bg-rose-50 p-3 text-sm text-rose-800">{jobError}</p>}
            {loading ? (
              <p role="status" className="rounded-xl border border-ink-200 bg-white p-5 text-sm text-ink-600">Loading available roles…</p>
            ) : jobs.length === 0 ? (
              <Card className="p-5 text-sm text-ink-600">No open roles match these filters. Try broadening your search.</Card>
            ) : (
              <div className="space-y-3">
                {jobs.map((job) => {
                  const tracked = trackedByPosting.get(job.id)
                  const logoUrl = safeHttpUrl(job.details?.company_logo_url)
                  return (
                    <button
                      type="button"
                      key={job.id}
                      onClick={() => selectJob(job)}
                      aria-pressed={selectedJobId === job.id}
                      className={`w-full rounded-2xl border bg-white p-4 text-left shadow-sm transition hover:border-brand-300 hover:shadow-md ${selectedJobId === job.id ? "border-brand-500 ring-2 ring-brand-100" : "border-ink-200"}`}
                    >
                      <div className="flex items-start gap-3">
                        {logoUrl ? (
                          <img src={logoUrl} alt="" className="size-11 shrink-0 rounded-lg border border-ink-100 object-contain p-1" />
                        ) : (
                          <div aria-hidden="true" className="grid size-11 shrink-0 place-items-center rounded-lg bg-brand-50 text-lg font-bold text-brand-700">
                            {(job.company || job.title || "?").trim().charAt(0).toUpperCase()}
                          </div>
                        )}
                        <div className="min-w-0 flex-1">
                          <h3 className="font-semibold leading-5 text-ink-950">{job.title}</h3>
                          <p className="mt-1 text-sm text-ink-600">{job.company || "Company not listed"}</p>
                          <p className="mt-2 truncate text-xs text-ink-500">
                            {[job.location, label(job.work_mode), label(job.employment_type)].filter(Boolean).join(" · ")}
                          </p>
                        </div>
                        {tracked && <ApplicationStatus status={tracked.status} />}
                      </div>
                      <div className="mt-3 flex flex-wrap gap-2">
                        {(job.required_skills || []).slice(0, 3).map((skill) => (
                          <span key={skill} className="rounded-full bg-ink-50 px-2.5 py-1 text-xs text-ink-700">{skill}</span>
                        ))}
                        {job.required_skills?.length > 3 && <span className="px-1 py-1 text-xs text-ink-500">+{job.required_skills.length - 3} more</span>}
                      </div>
                    </button>
                  )
                })}
              </div>
            )}
            {totalPages > 1 && (
              <div className="mt-4 flex items-center justify-between rounded-xl border border-ink-200 bg-white p-3">
                <Button variant="secondary" size="sm" disabled={page <= 1 || loading} onClick={() => setPage((value) => value - 1)}>Previous</Button>
                <span className="text-sm text-ink-600">Page {page} of {totalPages}</span>
                <Button variant="secondary" size="sm" disabled={page >= totalPages || loading} onClick={() => setPage((value) => value + 1)}>Next</Button>
              </div>
            )}
          </section>

          <section aria-label="Job details and application review" className="min-w-0">
            {jobLoading ? (
              <Card className="p-6"><p role="status" className="text-sm text-ink-600">Loading complete job description…</p></Card>
            ) : selectedJob ? (
              <Card className="p-5 sm:p-7">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="min-w-0">
                    <p className="text-xs font-semibold uppercase tracking-wide text-brand-700">Full job posting</p>
                    <h2 className="mt-1 break-words text-2xl font-bold text-ink-950">{selectedJob.title}</h2>
                    <p className="mt-1 text-base text-ink-600">{selectedJob.company || "Company not listed"}</p>
                  </div>
                  {!showApplicationForm && (
                    <div className="flex flex-wrap gap-2">
                      {existingApplication?.status !== "saved" && !existingApplication && (
                        <Button variant="secondary" size="sm" loading={busyKey === `save-${selectedJob.id}`} onClick={() => saveJob(selectedJob)}>
                          Save job
                        </Button>
                      )}
                      {existingApplication?.status === "saved" && <ApplicationStatus status="saved" />}
                      {existingApplication && existingApplication.status !== "saved" ? (
                        <ApplicationStatus status={existingApplication.status} />
                      ) : (
                        <Button size="sm" disabled={!selectedJob.is_active || selectedJob.is_expired} onClick={() => startApplication(selectedJob)}>
                          {selectedJob.is_expired ? "Applications closed" : existingApplication?.status === "saved" ? "Continue application" : "Apply"}
                        </Button>
                      )}
                    </div>
                  )}
                </div>

                <div className="mt-5 grid gap-3 rounded-xl bg-ink-50 p-4 text-sm sm:grid-cols-2">
                  <p><span className="font-semibold text-ink-800">Location:</span> <span className="text-ink-600">{selectedJob.location || "Not provided"}</span></p>
                  <p><span className="font-semibold text-ink-800">Work mode:</span> <span className="text-ink-600">{label(selectedJob.work_mode) || "Not provided"}</span></p>
                  <p><span className="font-semibold text-ink-800">Employment:</span> <span className="text-ink-600">{label(selectedJob.employment_type) || "Not provided"}</span></p>
                  <p><span className="font-semibold text-ink-800">Experience:</span> <span className="text-ink-600">{label(selectedJob.details?.experience_level) || "Not specified"}{selectedJob.details?.experience_years_min != null ? ` · ${selectedJob.details.experience_years_min}+ years` : ""}</span></p>
                  <p><span className="font-semibold text-ink-800">Salary:</span> <span className="text-ink-600">{formatSalary(selectedJob.details)}</span></p>
                  <p><span className="font-semibold text-ink-800">Deadline:</span> <span className="text-ink-600">{formatDeadline(selectedJob.details?.application_deadline)}</span></p>
                </div>

                <div className="mt-6">
                  <h3 className="font-semibold text-ink-950">Job description</h3>
                  <p className="mt-2 whitespace-pre-wrap break-words text-sm leading-7 text-ink-700">{selectedJob.description}</p>
                </div>
                <div className="mt-6 grid gap-5 sm:grid-cols-2">
                  <SkillList heading="Required qualifications" skills={selectedJob.required_skills} empty="No required skills listed." />
                  <SkillList heading="Preferred qualifications" skills={selectedJob.details?.preferred_skills} empty="No preferred skills listed." />
                </div>
                <p className="mt-5 text-xs text-ink-500">
                  Posted {new Date(selectedJob.created_at).toLocaleDateString()}
                  {selectedJob.details?.application_deadline ? ` · ${formatDeadline(selectedJob.details.application_deadline)}` : ""}
                </p>

                <Link
                  to={`/resume-ai?job_posting_id=${selectedJob.id}&return_to=%2Fapplications`}
                  className="mt-5 inline-flex text-sm font-semibold text-brand-800 underline underline-offset-2 hover:text-brand-950"
                >
                  Tailor a resume for this job in Resume AI Lab
                </Link>

                {showApplicationForm && (
                  <div className="mt-7 border-t border-ink-200 pt-6">
                    <ApplicationReview
                      step={applicationStep}
                      setStep={setApplicationStep}
                      job={selectedJob}
                      currentUser={currentUser}
                      profile={profile}
                      profileError={profileError}
                      resumeOptions={resumeOptions}
                      selectedResume={selectedResume}
                      setSelectedResume={setSelectedResume}
                      resumePreview={resumePreview}
                      resumeLoading={resumeLoading}
                      resumeError={resumeError}
                      previewSelectedResume={previewSelectedResume}
                      coverLetter={coverLetter}
                      setCoverLetter={setCoverLetter}
                      confirmSubmission={confirmSubmission}
                      setConfirmSubmission={setConfirmSubmission}
                      canSubmit={canSubmit}
                      submitting={busyKey === `apply-${selectedJob.id}`}
                      onSubmit={submitApplication}
                      onCancel={() => setShowApplicationForm(false)}
                    />
                  </div>
                )}
              </Card>
            ) : (
              <Card className="p-6 text-sm leading-6 text-ink-600">
                Select a role to read its complete job description, requirements, compensation and application details.
              </Card>
            )}
          </section>
        </div>

        <section aria-labelledby="tracked-jobs-heading" className="mt-10">
          <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 id="tracked-jobs-heading" className="text-xl font-semibold text-ink-950">Your saved jobs & applications</h2>
              <p className="mt-1 text-sm text-ink-600">Track status history and return to saved postings. Only the selected submitted resume is shared with the recruiter.</p>
            </div>
            <p className="text-sm text-ink-500">{applications.length} tracked</p>
          </div>
          {loading && applications.length === 0 ? (
            <p role="status" className="text-sm text-ink-600">Loading tracked jobs…</p>
          ) : applications.length === 0 ? (
            <Card className="p-5 text-sm text-ink-600">Your saved roles and submitted applications will appear here.</Card>
          ) : (
            <div className="grid gap-3 md:grid-cols-2">
              {applications.map((application) => (
                <Card key={application.id} className="min-w-0 p-5">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <h3 className="break-words font-semibold text-ink-950">{application.job_title}</h3>
                      <p className="mt-1 text-sm text-ink-600">{application.job_company || "Company not listed"}</p>
                      <p className="mt-2 text-xs text-ink-500">
                        {application.submitted_at ? `Submitted ${new Date(application.submitted_at).toLocaleDateString()}` : "Saved for later"}
                      </p>
                    </div>
                    <ApplicationStatus status={application.status} />
                  </div>
                  <div className="mt-4 flex flex-wrap gap-2">
                    {application.job_posting_id && (
                      <Button variant="secondary" size="sm" onClick={() => selectJob({ id: application.job_posting_id })}>
                        View posting
                      </Button>
                    )}
                    {application.status === "saved" && application.job_posting_id && (
                      <Button size="sm" onClick={() => startApplication({ id: application.job_posting_id })}>Continue application</Button>
                    )}
                    {application.status !== "saved" &&
                      !["withdrawn", "rejected", "offer"].includes(application.status) && (
                        <Button variant="secondary" size="sm" loading={busyKey === `withdraw-${application.id}`} onClick={() => withdraw(application)}>
                          Withdraw
                        </Button>
                      )}
                  </div>
                  {application.status_history?.length > 0 && (
                    <details className="mt-4 border-t border-ink-100 pt-3">
                      <summary className="cursor-pointer text-sm font-medium text-ink-700">Status history</summary>
                      <ol className="mt-3 space-y-2">
                        {application.status_history.map((event, index) => (
                          <li key={`${event.at || event.status}-${index}`} className="flex justify-between gap-3 text-xs text-ink-600">
                            <span>{label(event.status)} · {label(event.actor)}</span>
                            <time>{event.at ? new Date(event.at).toLocaleString() : "Time unavailable"}</time>
                          </li>
                        ))}
                      </ol>
                    </details>
                  )}
                </Card>
              ))}
            </div>
          )}
        </section>
      </div>
    </main>
  )
}

function SkillList({ heading, skills = [], empty }) {
  return (
    <div>
      <h3 className="text-sm font-semibold text-ink-950">{heading}</h3>
      {skills?.length ? (
        <ul className="mt-2 flex flex-wrap gap-2">
          {skills.map((skill) => <li key={skill} className="rounded-full border border-ink-200 bg-white px-3 py-1 text-xs text-ink-700">{skill}</li>)}
        </ul>
      ) : <p className="mt-2 text-sm text-ink-500">{empty}</p>}
    </div>
  )
}

function ApplicationReview({
  step, setStep, job, currentUser, profile, profileError,
  resumeOptions, selectedResume, setSelectedResume, resumePreview,
  resumeLoading, resumeError, previewSelectedResume,
  coverLetter, setCoverLetter, confirmSubmission, setConfirmSubmission,
  canSubmit, submitting, onSubmit, onCancel,
}) {
  const selected = resumeOptions.find((option) => option.value === selectedResume)
  const steps = ["Requirements", "Resume", "Your details", "Confirm"]
  const profileName = currentUser?.name || "Name not provided"

  return (
    <section aria-labelledby="application-review-heading" className="rounded-2xl bg-brand-50/60 p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-brand-800">Application review</p>
          <h3 id="application-review-heading" className="mt-1 text-lg font-semibold text-ink-950">Step {step + 1}: {steps[step]}</h3>
        </div>
        <Button type="button" variant="subtle" size="sm" onClick={onCancel}>Cancel</Button>
      </div>
      <ol aria-label="Application steps" className="my-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
        {steps.map((item, index) => (
          <li key={item} aria-current={index === step ? "step" : undefined} className={`rounded-lg px-2 py-2 text-center text-xs font-medium ${index === step ? "bg-brand-700 text-white" : index < step ? "bg-brand-100 text-brand-900" : "bg-white text-ink-500"}`}>
            {index + 1}. {item}
          </li>
        ))}
      </ol>

      {step === 0 && (
        <div>
          <h4 className="font-semibold text-ink-900">Review the employer’s requirements</h4>
          <p className="mt-2 text-sm leading-6 text-ink-700">The job description is shown above in full. Your resume will only be shared after you choose it and confirm the final application.</p>
          <div className="mt-3 rounded-lg border border-brand-200 bg-white p-3 text-sm">
            <p><span className="font-semibold">Required skills:</span> {job.required_skills?.length ? job.required_skills.join(", ") : "None listed"}</p>
            <p className="mt-2"><span className="font-semibold">Preferred skills:</span> {job.details?.preferred_skills?.length ? job.details.preferred_skills.join(", ") : "None listed"}</p>
          </div>
          <Button className="mt-4" type="button" onClick={() => setStep(1)}>Continue to resume selection</Button>
        </div>
      )}

      {step === 1 && (
        <div>
          <h4 className="font-semibold text-ink-900">Choose the resume to submit</h4>
          <p className="mt-1 text-sm text-ink-600">Only your uploaded originals and explicitly approved, reviewed Resume AI Lab versions are eligible.</p>
          {resumeError && <p role="alert" className="mt-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">{resumeError}</p>}
          {resumeOptions.length === 0 ? (
            <p className="mt-3 text-sm text-ink-600">No eligible resume is available. <Link className="font-semibold text-brand-800 underline" to="/resume-ai">Open Resume AI Lab</Link> to upload a resume or approve a version.</p>
          ) : (
            <fieldset className="mt-3 space-y-2">
              <legend className="sr-only">Select an application resume</legend>
              {resumeOptions.map((option) => (
                <label key={option.value} className={`flex cursor-pointer items-start gap-3 rounded-lg border p-3 ${selectedResume === option.value ? "border-brand-500 bg-white" : "border-ink-200 bg-white/70"}`}>
                  <input type="radio" name="application-resume" value={option.value} checked={selectedResume === option.value} onChange={() => { setSelectedResume(option.value) }} className="mt-1 accent-brand-700" />
                  <span className="min-w-0 text-sm font-medium text-ink-800">{option.name}</span>
                </label>
              ))}
            </fieldset>
          )}
          <div className="mt-3 flex flex-wrap gap-2">
            <Button type="button" variant="secondary" disabled={!selected || resumeLoading} loading={resumeLoading} onClick={previewSelectedResume}>Preview selected resume</Button>
          </div>
          {resumePreview?.kind === "pdf" && (
            <div className="mt-4 overflow-hidden rounded-lg border border-ink-200 bg-white">
              <iframe title="Approved resume PDF preview" src={resumePreview.url} className="h-[28rem] w-full" />
            </div>
          )}
          {resumePreview?.kind === "document" && (
            <div className="mt-4 rounded-lg border border-ink-200 bg-white p-4">
              <a href={resumePreview.url} download={resumePreview.filename} className="text-sm font-semibold text-brand-800 underline">
                Open or download original document
              </a>
              <p className="mt-3 text-xs font-semibold uppercase text-ink-500">Extracted text for review</p>
              <pre className="mt-2 max-h-80 overflow-auto whitespace-pre-wrap break-words font-sans text-sm leading-6 text-ink-700">{resumePreview.text}</pre>
            </div>
          )}
          <div className="mt-4 flex flex-wrap gap-2">
            <Button type="button" variant="secondary" onClick={() => setStep(0)}>Back</Button>
            <Button type="button" disabled={!selected || !resumePreview} onClick={() => setStep(2)}>Continue to candidate details</Button>
          </div>
        </div>
      )}

      {step === 2 && (
        <div>
          <h4 className="font-semibold text-ink-900">Confirm your candidate details</h4>
          {profileError && <p role="alert" className="mt-2 text-sm text-rose-700">{profileError}</p>}
          <dl className="mt-3 grid gap-3 rounded-lg border border-ink-200 bg-white p-4 sm:grid-cols-2">
            <div><dt className="text-xs font-semibold uppercase text-ink-500">Name</dt><dd className="mt-1 text-sm text-ink-900">{profileName}</dd></div>
            <div><dt className="text-xs font-semibold uppercase text-ink-500">Email</dt><dd className="mt-1 break-all text-sm text-ink-900">{currentUser?.email || "Email not provided"}</dd></div>
            <div><dt className="text-xs font-semibold uppercase text-ink-500">Phone</dt><dd className="mt-1 text-sm text-ink-900">{profile?.phone || "Not provided"}</dd></div>
            <div><dt className="text-xs font-semibold uppercase text-ink-500">Location</dt><dd className="mt-1 text-sm text-ink-900">{[profile?.current_city, profile?.current_state, profile?.current_country].filter(Boolean).join(", ") || "Not provided"}</dd></div>
          </dl>
          <Link to="/profile" className="mt-2 inline-flex text-sm font-semibold text-brand-800 underline">Edit candidate profile</Link>
          <label className="mt-5 block text-sm font-medium text-ink-800">
            Optional cover letter
            <textarea value={coverLetter} onChange={(event) => setCoverLetter(event.target.value)} maxLength={2000} rows={5} placeholder="Write a short note for the hiring team. Do not include information you do not want shared." className="mt-2 w-full resize-y rounded-lg border border-ink-300 bg-white px-3 py-2 font-normal" />
          </label>
          <p className="mt-1 text-right text-xs text-ink-500">{coverLetter.length}/2000</p>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button type="button" variant="secondary" onClick={() => setStep(1)}>Back</Button>
            <Button type="button" disabled={!selected || !resumePreview} onClick={() => { setConfirmSubmission(false); setStep(3) }}>Review final application</Button>
          </div>
        </div>
      )}

      {step === 3 && (
        <div>
          <h4 className="font-semibold text-ink-900">Final application review</h4>
          <dl className="mt-3 space-y-3 rounded-lg border border-ink-200 bg-white p-4 text-sm">
            <div><dt className="font-semibold text-ink-800">Position</dt><dd className="mt-1 text-ink-700">{job.title} · {job.company || "Company not listed"}</dd></div>
            <div><dt className="font-semibold text-ink-800">Resume shared</dt><dd className="mt-1 break-words text-ink-700">{selected?.name || "No resume selected"}</dd></div>
            <div><dt className="font-semibold text-ink-800">Applicant</dt><dd className="mt-1 text-ink-700">{profileName} · {currentUser?.email || "Email not provided"}</dd></div>
            <div><dt className="font-semibold text-ink-800">Cover letter</dt><dd className="mt-1 whitespace-pre-wrap break-words text-ink-700">{coverLetter.trim() || "No cover letter added."}</dd></div>
          </dl>
          <label className="mt-4 flex items-start gap-3 rounded-lg border border-brand-200 bg-white p-3 text-sm text-ink-800">
            <input type="checkbox" checked={confirmSubmission} onChange={(event) => setConfirmSubmission(event.target.checked)} className="mt-0.5 size-4 accent-brand-700" />
            <span>I reviewed this application and confirm the selected resume and details may be shared with this job’s recruiter.</span>
          </label>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button type="button" variant="secondary" onClick={() => { setConfirmSubmission(false); setStep(2) }}>Back and edit</Button>
            <Button type="button" disabled={!canSubmit} loading={submitting} onClick={onSubmit}>Submit application</Button>
          </div>
          {!canSubmit && <p className="mt-2 text-xs text-ink-500">Preview an eligible resume and confirm the final review to enable submission.</p>}
        </div>
      )}
    </section>
  )
}

export default Applications
