import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import Card from "../components/ui/Card"
import { getOpenApplicationJobs } from "../services/api"

function OpenJobs() {
  const [jobs, setJobs] = useState(null)
  const [error, setError] = useState("")
  useEffect(() => { getOpenApplicationJobs().then(setJobs).catch((e) => { setJobs([]); setError(e.message) }) }, [])
  return <main className="mx-auto max-w-5xl space-y-4 px-4 py-8"><header><h1 className="text-3xl font-bold text-ink-950">Open recruiter jobs</h1><p className="mt-2 text-sm text-ink-600">Tailor and approve a resume version before applying.</p></header>{error && <p role="alert" className="rounded-lg bg-rose-50 p-3 text-rose-800">{error}</p>}{jobs === null ? <p role="status">Loading jobs…</p> : jobs.length === 0 ? <Card className="p-6 text-sm text-ink-600">No active recruiter postings are available.</Card> : jobs.map((job) => <Card key={job.job_posting_id} className="space-y-3 p-5"><div><h2 className="text-xl font-semibold">{job.title}</h2><p className="text-sm text-ink-600">{job.company || "Company"}{job.location ? ` · ${job.location}` : ""}</p></div><p className="whitespace-pre-line text-sm text-ink-700">{job.description}</p><p className="text-xs text-ink-500">{job.required_skills?.length ? `Required skills: ${job.required_skills.join(", ")}` : "Requirements in description"}</p><Link className="inline-flex rounded-lg bg-brand-700 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-800" to={`/resume-lab?job_posting_id=${job.job_posting_id}`}>Tailor resume and apply</Link></Card>)}</main>
}
export default OpenJobs
