import { useCallback, useEffect, useState } from "react"

import Button from "../../components/ui/Button"
import Card from "../../components/ui/Card"
import {
  getRecruiterApplications,
  updateRecruiterApplication,
} from "../../services/api"

const nextStatuses = ["in_review", "assessment", "interview", "rejected", "offer"]

function RecruiterApplications() {
  const [applications, setApplications] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")
  const [busyApplication, setBusyApplication] = useState(null)

  const loadApplications = useCallback(async () => {
    try {
      setApplications(await getRecruiterApplications())
      setError("")
    } catch (requestError) {
      setError(requestError?.message || "Unable to load candidate applications.")
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    getRecruiterApplications()
      .then((items) => {
        if (active) {
          setApplications(items)
          setError("")
        }
      })
      .catch((requestError) => {
        if (active) setError(requestError?.message || "Unable to load candidate applications.")
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => { active = false }
  }, [])

  async function updateStatus(application, status) {
    setBusyApplication({ id: application.id, status })
    setLoading(true)
    setError("")
    try {
      await updateRecruiterApplication(application.id, status)
      await loadApplications()
    } catch (requestError) {
      setError(requestError?.message || "Unable to update application status.")
      setLoading(false)
    } finally {
      setBusyApplication(null)
    }
  }

  return (
    <main className="min-h-screen bg-canvas px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
      <div className="mx-auto max-w-5xl">
        <header className="mb-8">
          <p className="text-sm font-medium uppercase tracking-wide text-ink-500">
            Recruiter workspace
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-ink-950 sm:text-3xl">
            Candidate applications
          </h1>
          <p className="mt-2 text-sm text-ink-600">
            Applications are visible only to the recruiter who owns each posting.
          </p>
        </header>
        {error && <p role="alert" className="mb-5 rounded-lg bg-rose-50 p-4 text-sm text-rose-800">{error}</p>}
        {loading ? (
          <p role="status" className="text-sm text-ink-600">Loading candidate applications…</p>
        ) : applications.length === 0 ? (
          <Card className="p-6 text-sm text-ink-600">No submitted applications are available for your postings yet.</Card>
        ) : (
          <div className="space-y-3">
            {applications.map((application) => (
              <Card key={application.id} className="flex flex-wrap items-center justify-between gap-4 p-5">
                <div>
                  <h2 className="font-semibold text-ink-950">{application.job_title}</h2>
                  <p className="mt-1 text-sm text-ink-700">{application.candidate_name}</p>
                  <p className="text-sm text-ink-600">{application.candidate_email}</p>
                  <p className="mt-1 text-xs font-medium uppercase tracking-wide text-ink-500">
                    Status: {application.status.replaceAll("_", " ")}
                  </p>
                </div>
                {!["rejected", "offer", "withdrawn"].includes(application.status) && (
                  <div className="flex flex-wrap gap-2">
                    {nextStatuses.map((status) => (
                      <Button
                        key={status}
                        variant={status === application.status ? "subtle" : "secondary"}
                        size="sm"
                        disabled={status === application.status || busyApplication?.id === application.id}
                        loading={busyApplication?.id === application.id && busyApplication.status === status}
                        onClick={() => updateStatus(application, status)}
                      >
                        {status.replaceAll("_", " ")}
                      </Button>
                    ))}
                  </div>
                )}
              </Card>
            ))}
          </div>
        )}
      </div>
    </main>
  )
}

export default RecruiterApplications
