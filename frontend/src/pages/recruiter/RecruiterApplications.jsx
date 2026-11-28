import { useCallback, useEffect, useRef, useState } from "react"

import Button from "../../components/ui/Button"
import Card from "../../components/ui/Card"
import {
  getRecruiterApplications,
  previewRecruiterApplicationResume,
  updateRecruiterApplication,
} from "../../services/api"

const nextStatuses = ["in_review", "assessment", "interview", "rejected", "offer"]

function RecruiterApplications() {
  const [applications, setApplications] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")
  const [busyApplication, setBusyApplication] = useState(null)
  const [resumePreviews, setResumePreviews] = useState({})
  const [resumeLoading, setResumeLoading] = useState(null)
  const resumePreviewsRef = useRef(resumePreviews)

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

  useEffect(() => {
    resumePreviewsRef.current = resumePreviews
  }, [resumePreviews])

  useEffect(() => () => {
    Object.values(resumePreviewsRef.current).forEach((preview) => URL.revokeObjectURL(preview.url))
  }, [])

  async function toggleResume(application) {
    if (resumePreviews[application.id]) {
      URL.revokeObjectURL(resumePreviews[application.id].url)
      setResumePreviews((current) => {
        const next = { ...current }
        delete next[application.id]
        return next
      })
      return
    }
    setResumeLoading(application.id)
    setError("")
    try {
      const result = await previewRecruiterApplicationResume(application.id)
      const url = URL.createObjectURL(result.blob)
      setResumePreviews((current) => ({
        ...current,
        [application.id]: { url, type: result.blob.type, name: application.resume_name || "submitted-resume" },
      }))
    } catch (requestError) {
      setError(requestError?.message || "Unable to open the submitted resume.")
    } finally {
      setResumeLoading(null)
    }
  }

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
              <Card key={application.id} className="min-w-0 p-5">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="min-w-0">
                    <h2 className="break-words font-semibold text-ink-950">{application.job_title}</h2>
                    <p className="mt-1 text-sm text-ink-700">{application.candidate_name}</p>
                    <p className="break-all text-sm text-ink-600">{application.candidate_email}</p>
                    {(application.candidate_phone || application.candidate_location) && (
                      <p className="mt-1 text-sm text-ink-600">
                        {[application.candidate_phone, application.candidate_location].filter(Boolean).join(" · ")}
                      </p>
                    )}
                    <p className="mt-2 text-xs font-medium uppercase tracking-wide text-ink-500">
                      Status: {application.status.replaceAll("_", " ")}
                      {application.submitted_at ? ` · Submitted ${new Date(application.submitted_at).toLocaleDateString()}` : ""}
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
                </div>

                <div className="mt-4 grid gap-4 border-t border-ink-100 pt-4 lg:grid-cols-2">
                  <section>
                    <h3 className="text-sm font-semibold text-ink-900">Submitted resume</h3>
                    {application.blind_hiring ? (
                      <p className="mt-1 text-sm text-ink-600">Resume access is hidden while blind hiring is enabled.</p>
                    ) : application.resume_available ? (
                      <div className="mt-2">
                        <p className="break-words text-sm text-ink-700">{application.resume_name || "Submitted resume"}</p>
                        <Button
                          type="button"
                          variant="secondary"
                          size="sm"
                          className="mt-2"
                          loading={resumeLoading === application.id}
                          onClick={() => toggleResume(application)}
                        >
                          {resumePreviews[application.id] ? "Close resume preview" : "Open submitted resume"}
                        </Button>
                        {resumePreviews[application.id] && (
                          <div className="mt-3 overflow-hidden rounded-lg border border-ink-200 bg-white">
                            {resumePreviews[application.id].type === "application/pdf" ? (
                              <iframe title={`Submitted resume for ${application.job_title}`} src={resumePreviews[application.id].url} className="h-[32rem] w-full" />
                            ) : (
                              <a href={resumePreviews[application.id].url} download={resumePreviews[application.id].name} className="m-4 inline-flex text-sm font-semibold text-brand-800 underline">
                                Download submitted resume
                              </a>
                            )}
                          </div>
                        )}
                      </div>
                    ) : <p className="mt-1 text-sm text-ink-600">No resume reference is available for this application.</p>}
                    {application.cover_letter && (
                      <details className="mt-3">
                        <summary className="cursor-pointer text-sm font-medium text-ink-800">Candidate cover letter</summary>
                        <p className="mt-2 whitespace-pre-wrap break-words rounded-lg bg-ink-50 p-3 text-sm leading-6 text-ink-700">{application.cover_letter}</p>
                      </details>
                    )}
                  </section>

                  <section>
                    <h3 className="text-sm font-semibold text-ink-900">Candidate profile</h3>
                    {application.candidate_profile ? (
                      <details className="mt-1">
                        <summary className="cursor-pointer text-sm text-brand-800 underline">View candidate experience and qualifications</summary>
                        <CandidateProfileSummary profile={application.candidate_profile} />
                      </details>
                    ) : <p className="mt-1 text-sm text-ink-600">No candidate profile has been added.</p>}
                  </section>
                </div>

                {application.status_history?.length > 0 && (
                  <details className="mt-4 border-t border-ink-100 pt-3">
                    <summary className="cursor-pointer text-sm font-medium text-ink-700">Application status history</summary>
                    <ol className="mt-3 space-y-2">
                      {application.status_history.map((event, index) => (
                        <li key={`${event.at || event.status}-${index}`} className="flex flex-wrap justify-between gap-2 text-xs text-ink-600">
                          <span>{event.status?.replaceAll("_", " ")} · {event.actor}</span>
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
      </div>
    </main>
  )
}

function CandidateProfileSummary({ profile }) {
  const skills = profile.skills || []
  const experience = profile.experience || []
  const education = profile.education || []
  const projects = profile.projects || []
  const certifications = profile.certifications || []
  return (
    <div className="mt-3 space-y-4 rounded-lg bg-ink-50 p-4 text-sm">
      {profile.headline && <p className="font-medium text-ink-900">{profile.headline}</p>}
      {profile.professional_summary && <p className="whitespace-pre-wrap leading-6 text-ink-700">{profile.professional_summary}</p>}
      {skills.length > 0 && <ProfileList title="Skills" items={skills.map((item) => `${item.name}${item.proficiency ? ` · ${item.proficiency}` : ""}`)} />}
      {experience.length > 0 && <ProfileList title="Experience" items={experience.map((item) => `${item.title} — ${item.company}${item.start_date ? ` (${item.start_date}${item.end_date ? `–${item.end_date}` : item.is_current ? "–present" : ""})` : ""}${item.description ? `\n${item.description}` : ""}`)} />}
      {education.length > 0 && <ProfileList title="Education" items={education.map((item) => `${item.degree || "Education"}${item.field_of_study ? `, ${item.field_of_study}` : ""} — ${item.institution}`)} />}
      {projects.length > 0 && <ProfileList title="Projects" items={projects.map((item) => `${item.name}${item.role ? ` · ${item.role}` : ""}${item.description ? `\n${item.description}` : ""}`)} />}
      {certifications.length > 0 && <ProfileList title="Certifications" items={certifications.map((item) => `${item.name}${item.issuing_organization ? ` — ${item.issuing_organization}` : ""}`)} />}
      {!skills.length && !experience.length && !education.length && !projects.length && !certifications.length && (
        <p className="text-ink-600">No structured qualifications are listed in the profile.</p>
      )}
    </div>
  )
}

function ProfileList({ title, items }) {
  return (
    <div>
      <h4 className="font-semibold text-ink-800">{title}</h4>
      <ul className="mt-1 list-inside list-disc space-y-1 whitespace-pre-wrap text-ink-700">
        {items.map((item, index) => <li key={`${title}-${index}`}>{item}</li>)}
      </ul>
    </div>
  )
}

export default RecruiterApplications
