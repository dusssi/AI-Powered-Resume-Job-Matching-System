import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import Card from "../components/ui/Card"
import Button from "../components/ui/Button"
import { getCandidateApplications } from "../services/api"

function ApplicationsPage() {
  const [rows, setRows] = useState(null)
  const [error, setError] = useState("")
  useEffect(() => { getCandidateApplications().then(setRows).catch((e) => { setRows([]); setError(e.message) }) }, [])
  return <main className="mx-auto max-w-4xl space-y-4 px-4 py-8"><header><h1 className="text-3xl font-bold text-ink-950">Applications</h1><p className="mt-2 text-sm text-ink-600">Track applications submitted with your approved resume versions.</p></header>{error && <p role="alert" className="rounded-lg bg-rose-50 p-3 text-rose-800">{error}</p>}{rows === null ? <p role="status">Loading applications…</p> : rows.length === 0 ? <Card className="p-6 text-sm text-ink-600">No applications yet. Tailor and approve a resume for an open recruiter posting before applying.</Card> : rows.map((item) => <Card key={item.id} className="flex flex-wrap items-center justify-between gap-3 p-5"><div><h2 className="font-semibold text-ink-950">{item.job_title}</h2><p className="text-sm text-ink-600">{item.job_company || "Company"} · Submitted {new Date(item.submitted_at).toLocaleDateString()}</p></div><span className="rounded-full bg-brand-50 px-3 py-1 text-sm font-medium text-brand-800">{item.status.replaceAll("_", " ")}</span></Card>)}<Link to="/dashboard"><Button variant="secondary">Back to matches</Button></Link></main>
}
export default ApplicationsPage
