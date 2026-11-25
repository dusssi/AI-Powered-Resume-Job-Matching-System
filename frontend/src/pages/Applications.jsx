import { useCallback, useEffect, useState } from "react"

import Button from "../components/ui/Button"
import Card from "../components/ui/Card"
import {
  createApplication,
  getAvailableJobs,
  getMyApplications,
  updateMyApplication,
} from "../services/api"

function Applications() {
  const [applications, setApplications] = useState([])
  const [jobs, setJobs] = useState([])
  const [loading, setLoading] = useState(true)
  const [jobError, setJobError] = useState("")
  const [error, setError] = useState("")
  const [busyKey, setBusyKey] = useState("")

  const loadData = useCallback(async () => {
    const [applicationResult, jobResult] = await Promise.allSettled([
      getMyApplications(),
      getAvailableJobs(),
    ])
    setError("")
    if (applicationResult.status === "fulfilled") {
      setApplications(applicationResult.value || [])
    } else {
      setError(applicationResult.reason?.message || "Unable to load applications.")
    }
    if (jobResult.status === "fulfilled") {
      setJobs(jobResult.value || [])
      setJobError("")
    } else {
      setJobError(jobResult.reason?.message || "Unable to load available jobs.")
    }
    setLoading(false)
  }, [])

  useEffect(() => {
    let active = true
    Promise.allSettled([getMyApplications(), getAvailableJobs()]).then(
      ([applicationResult, jobResult]) => {
        if (!active) return
        if (applicationResult.status === "fulfilled") {
          setApplications(applicationResult.value || [])
        } else {
          setError(applicationResult.reason?.message || "Unable to load applications.")
        }
        if (jobResult.status === "fulfilled") {
          setJobs(jobResult.value || [])
        } else {
          setJobError(jobResult.reason?.message || "Unable to load available jobs.")
        }
        setLoading(false)
      }
    )
    return () => { active = false }
  }, [])

  async function saveOrApply(payload, key) {
    setBusyKey(key)
    setLoading(true)
    setError("")
    try {
      await createApplication(payload)
      await loadData()
    } catch (requestError) {
      setError(requestError?.message || "Unable to update this application.")
      setLoading(false)
    } finally {
      setBusyKey("")
    }
  }

  async function withdraw(application) {
    setBusyKey(`withdraw-${application.id}`)
    setLoading(true)
    setError("")
    try {
      await updateMyApplication(application.id, { status: "withdrawn" })
      await loadData()
    } catch (requestError) {
      setError(requestError?.message || "Unable to withdraw this application.")
      setLoading(false)
    } finally {
      setBusyKey("")
    }
  }

  const trackedPostingIds = new Set(
    applications.map((application) => application.job_posting_id).filter(Boolean)
  )

  return (
    <main className="min-h-screen bg-canvas px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
      <div className="mx-auto max-w-5xl">
        <header className="mb-8 rounded-2xl border border-brand-200 bg-gradient-to-br from-brand-50 to-white p-6 sm:p-8">
          <p className="text-sm font-medium uppercase tracking-wide text-ink-500">
            Candidate workspace
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-ink-950 sm:text-3xl">
            Saved jobs & applications
          </h1>
          <p className="mt-2 text-sm text-ink-600">
            Track jobs you saved and applications you submitted.
          </p>
        </header>

        {!loading && !error && <dl aria-label="Application overview" className="mb-8 grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            ['Tracked', applications.length],
            ['Saved', applications.filter(item=>item.status==='saved').length],
            ['Submitted', applications.filter(item=>item.status==='submitted').length],
            ['Interviewing', applications.filter(item=>item.status==='interview').length],
          ].map(([label,count])=><div key={label} className="rounded-xl border border-ink-200 bg-white p-4 shadow-sm"><dt className="text-sm text-ink-600">{label}</dt><dd className="mt-2 text-2xl font-semibold tabular-nums text-ink-950">{count}</dd></div>)}
        </dl>}

        {error && <p role="alert" className="mb-5 rounded-lg bg-rose-50 p-4 text-sm text-rose-800">{error}</p>}

        <Card className="mb-8 p-4 sm:p-6">
          <h2 className="text-xl font-semibold text-ink-950">Open recruiter postings</h2>
          {jobError && <p role="alert" className="mt-3 text-sm text-rose-700">{jobError}</p>}
          {!jobError && jobs.length === 0 && !loading && (
            <p className="mt-3 text-sm text-ink-600">There are no active recruiter postings right now.</p>
          )}
          <ul className="mt-4 divide-y divide-ink-100">
            {jobs.map((job) => (
              <li key={job.id} className="flex flex-wrap items-center justify-between gap-3 py-4">
                <div>
                  <h3 className="font-semibold text-ink-900">{job.title}</h3>
                  <p className="text-sm text-ink-600">
                    {[job.company, job.location].filter(Boolean).join(" · ")}
                  </p>
                </div>
                {trackedPostingIds.has(job.id) ? (
                  <span className="text-sm font-medium text-ink-500">Already tracked</span>
                ) : (
                  <div className="flex gap-2">
                    <Button
                      variant="secondary"
                      size="sm"
                      loading={busyKey === `save-${job.id}`}
                      onClick={() => saveOrApply({ job_posting_id: job.id, action: "save" }, `save-${job.id}`)}
                    >
                      Save
                    </Button>
                    <Button
                      size="sm"
                      loading={busyKey === `apply-${job.id}`}
                      onClick={() => saveOrApply({ job_posting_id: job.id, action: "apply" }, `apply-${job.id}`)}
                    >
                      Apply
                    </Button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        </Card>

        <section aria-labelledby="application-list-heading">
          <h2 id="application-list-heading" className="mb-4 text-xl font-semibold text-ink-950">
            Your tracked jobs
          </h2>
          {loading ? (
            <p role="status" className="text-sm text-ink-600">Loading applications…</p>
          ) : applications.length === 0 ? (
            <Card className="p-4 text-sm text-ink-600 sm:p-6">You have not saved or applied to any jobs yet.</Card>
          ) : (
            <div className="space-y-3">
              {applications.map((application) => (
                <Card key={application.id} className="flex flex-wrap items-center justify-between gap-4 p-5">
                  <div>
                    <h3 className="font-semibold text-ink-950">{application.job_title}</h3>
                    <p className="text-sm text-ink-600">{application.job_company || "Company not listed"}</p>
                    <p className="mt-1 text-xs font-medium uppercase tracking-wide text-ink-500">
                      Status: {application.status.replaceAll("_", " ")}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {application.status === "saved" && (
                      <Button
                        size="sm"
                        loading={busyKey === `apply-saved-${application.id}`}
                        onClick={() => saveOrApply({
                          ...(application.job_posting_id
                            ? { job_posting_id: application.job_posting_id }
                            : {
                                external_job_id: application.external_job_id,
                                resume_id: application.resume_id,
                              }),
                          action: "apply",
                        }, `apply-saved-${application.id}`)}
                      >
                        Submit application
                      </Button>
                    )}
                    {application.status !== "saved" &&
                      !["withdrawn", "rejected", "offer"].includes(application.status) && (
                        <Button
                          variant="secondary"
                          size="sm"
                          loading={busyKey === `withdraw-${application.id}`}
                          onClick={() => withdraw(application)}
                        >
                          Withdraw
                        </Button>
                      )}
                  </div>
                </Card>
              ))}
            </div>
          )}
        </section>
      </div>
    </main>
  )
}

export default Applications
