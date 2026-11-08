import { useEffect, useState } from "react"
import { useSearchParams } from "react-router-dom"
import SkillGapPanel from "../components/SkillGapPanel"
import { getMatchedJobs, getMyResumes } from "../services/api"

export default function SkillGapPage() {
  const [params, setParams] = useSearchParams()
  const [resumes, setResumes] = useState([])
  const [resumeId, setResumeId] = useState(params.get("resume_id") || "")
  const [jobs, setJobs] = useState([])
  const [jobId, setJobId] = useState(params.get("external_job_id") || "")
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")
  const [retry, setRetry] = useState(0)
  useEffect(() => {
    let active = true
    const currentJobId = jobId
    getMyResumes()
      .then((data) => {
        if (!active) return
        const rows = data?.resumes || []
        setResumes(rows)
        const chosen = rows.some((row) => String(row.resume_id) === String(resumeId)) ? resumeId : String(rows[0]?.resume_id || "")
        setResumeId(chosen)
        return chosen ? getMatchedJobs(chosen, 50) : null
      })
      .then((data) => { if (active) { const matches = data?.matches || []; setJobs(matches); if (!matches.some((job) => job.external_id === currentJobId)) setJobId(matches[0]?.external_id || "") } })
      .catch((reason) => { if (active) setError(reason?.message || "Unable to load skill-gap selections.") })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [retry, resumeId, jobId])

  function chooseResume(value) {
    setLoading(true)
    setError("")
    setResumeId(value)
    setJobId("")
    setJobs([])
    setLoading(false)
  }

  const selectedJob = jobs.find((job) => job.external_id === jobId)
  return <main className="mx-auto max-w-4xl space-y-5 px-4 py-8">
    <header><h1 className="text-3xl font-bold">Skill gap analysis</h1><p className="mt-2 text-sm text-gray-600">Compare a selected resume with a job match. Skills not detected in your evidence are not proof that you lack them.</p></header>
    {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}<button className="ml-3 underline" onClick={() => { setLoading(true); setError(""); setRetry((n) => n + 1) }}>Retry</button></div>}
    {loading ? <p role="status">Loading resumes and job matches…</p> : resumes.length === 0 ? <p role="status">Upload a resume and find job matches to start a skill-gap analysis.</p> : <section className="space-y-4 rounded-xl border border-gray-200 bg-white p-4">
      <label className="block text-sm font-medium">Resume<select className="mt-1 block w-full rounded border p-2" value={resumeId} onChange={(event) => chooseResume(event.target.value)}>{resumes.map((resume) => <option key={resume.resume_id} value={resume.resume_id}>{resume.filename}</option>)}</select></label>
      <label className="block text-sm font-medium">Matched job<select className="mt-1 block w-full rounded border p-2" value={jobId} onChange={(event) => { setJobId(event.target.value); setParams({ resume_id: resumeId, external_job_id: event.target.value }) }}><option value="">Select a job</option>{jobs.map((job) => <option key={job.external_id} value={job.external_id}>{job.title}{job.company ? ` — ${job.company}` : ""}</option>)}</select></label>
      {selectedJob ? <SkillGapPanel job={selectedJob} resumeId={resumeId} /> : <p role="status">{jobs.length ? "Select a matched job to view its skill gap." : "No matched jobs are available for this resume yet."}</p>}
    </section>}
  </main>
}
