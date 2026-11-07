import { useEffect, useMemo, useState } from "react"
import { Link, useSearchParams } from "react-router-dom"
import Card from "../components/ui/Card"
import Button from "../components/ui/Button"
import { getMyResumes, previewResumeDraft, saveResumeVersion, approveResumeVersion, downloadResumeVersion, submitCandidateApplication } from "../services/api"

function ResumeAILab() {
  const [params] = useSearchParams()
  const resumeIdParam = params.get("resume_id")
  const externalJobId = params.get("external_job_id")
  const postingId = params.get("job_posting_id")
  const target = useMemo(() => ({ ...(externalJobId ? { external_job_id: externalJobId } : {}), ...(postingId ? { job_posting_id: Number(postingId) } : {}) }), [externalJobId, postingId])
  const [resumes, setResumes] = useState([])
  const [resumeId, setResumeId] = useState(resumeIdParam || "")
  const [draft, setDraft] = useState(null)
  const [version, setVersion] = useState(null)
  const [confirmReviewed, setConfirmReviewed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")

  useEffect(() => { getMyResumes().then((rows) => { setResumes(rows || []); if (!resumeIdParam && rows?.length) setResumeId(String(rows[0].id)) }).catch((e) => setError(e.message)) }, [resumeIdParam])

  const sections = draft?.sections || []
  function editItem(sectionIndex, itemIndex, text) {
    setDraft((current) => ({ ...current, sections: current.sections.map((section, si) => si !== sectionIndex ? section : { ...section, items: section.items.map((item, ii) => ii === itemIndex ? { ...item, text } : item) }) }))
  }
  async function run(action) {
    setBusy(true); setError(""); setNotice("")
    try { await action() } catch (e) { setError(e.message || "The request could not be completed.") } finally { setBusy(false) }
  }
  function requestBody() { return { source_resume_id: Number(resumeId), ...target } }
  function save() { return run(async () => { const saved = await saveResumeVersion({ ...requestBody(), variant_name: "Job-specific draft", sections: sections.map(({ heading, items }) => ({ heading, items: items.map(({ text }) => ({ text })) })) }); setVersion(saved); setNotice(`Saved version ${saved.version_number}. Original resume remains unchanged.`) }) }
  function approve() { if (!version) return; return run(async () => { const saved = await approveResumeVersion(version.id, confirmReviewed); setVersion(saved); setNotice("This resume version is approved and ready to apply.") }) }
  function exportFile(format) { if (!version) return; return run(async () => { const blob = await downloadResumeVersion(version.id, format); const url = URL.createObjectURL(blob); const anchor = document.createElement("a"); anchor.href = url; anchor.download = `resume-version-${version.id}.${format}`; anchor.click(); URL.revokeObjectURL(url) }) }
  function apply() { if (!version) return; return run(async () => { await submitCandidateApplication(version.id); setNotice("Application submitted. Track its status in Applications.") }) }

  return <main className="mx-auto max-w-5xl space-y-5 px-4 py-8 sm:px-6">
    <header><p className="text-sm font-medium uppercase tracking-wide text-ink-500">CareerMatch AI</p><h1 className="mt-1 text-3xl font-bold text-ink-950">Resume AI Lab</h1><p className="mt-2 text-sm text-ink-600">Review a source-based draft, save an immutable version, approve it yourself, then export or apply.</p></header>
    {error && <p role="alert" className="rounded-lg bg-rose-50 p-3 text-rose-800">{error}</p>}{notice && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-emerald-800">{notice}</p>}
    <Card className="space-y-4 p-5"><div className="grid gap-4 sm:grid-cols-2"><label className="text-sm font-medium">Source resume<select className="mt-1 block w-full rounded-lg border p-2" value={resumeId} onChange={(e) => setResumeId(e.target.value)}><option value="">Select resume</option>{resumes.map((resume) => <option key={resume.id} value={resume.id}>{resume.original_filename || `Resume ${resume.id}`}</option>)}</select></label><p className="text-sm text-ink-600">Selected job: {externalJobId || (postingId ? `Recruiter posting #${postingId}` : "Missing job target")}</p></div><Button disabled={busy || !resumeId || !Object.keys(target).length} onClick={() => run(async () => { const data = await previewResumeDraft(requestBody()); setDraft(data); setVersion(null); setNotice("Draft generated. Review every statement and edit as needed.") })}>{busy ? "Working…" : "Analyze and generate draft"}</Button></Card>
    {draft && <><Card className="p-5"><h2 className="text-lg font-semibold">ATS-style comparison</h2><p className="mt-1 text-3xl font-bold text-brand-700">Original {draft.analysis?.overall_score ?? "—"}/100</p><p className="text-xs text-ink-500">Deterministic text comparison, not a proprietary ATS score or factual verification.</p><div className="mt-4 grid gap-3 sm:grid-cols-2">{Object.entries(draft.analysis?.dimensions || {}).map(([name, dim]) => <div key={name} className="rounded-lg bg-ink-50 p-3"><strong>{name.replaceAll("_", " ")}: {dim.score ?? "Unavailable"}</strong><p className="mt-1 text-xs text-ink-600">{dim.explanation}</p></div>)}</div></Card>
      {sections.map((section, si) => <Card key={section.heading} className="space-y-3 p-5"><h2 className="text-lg font-semibold">{section.heading}</h2>{section.items.map((item, ii) => <div key={`${si}-${ii}`}><textarea aria-label={`${section.heading} item ${ii + 1}`} className="min-h-20 w-full rounded-lg border border-ink-200 p-3 text-sm" value={item.text} onChange={(e) => editItem(si, ii, e.target.value)} />{item.evidence?.length > 0 && <p className="mt-1 text-xs text-ink-500">Source: {item.evidence.map((source) => `${source.source_type} ${source.field}`).join(", ")}</p>}</div>)}</Card>)}
      <Card className="space-y-3 p-5"><p className="text-sm text-ink-700">Unsupported claims: {draft.unsupported_claims?.length || 0}. Review-required items: {draft.review_claims?.length || 0}. Only save claims you can support.</p><Button disabled={busy} onClick={save}>Save new version</Button>{version && <div className="flex flex-wrap items-center gap-3"><span className="text-sm">Version {version.version_number} · {version.approval_status}</span>{version.content.review_count > 0 && <label className="text-sm"><input type="checkbox" checked={confirmReviewed} onChange={(e) => setConfirmReviewed(e.target.checked)} /> I manually reviewed partially matched statements</label>}<Button disabled={busy || version.approval_status === "approved"} onClick={approve}>Approve this version</Button><Button variant="secondary" disabled={busy} onClick={() => exportFile("docx")}>Export DOCX</Button><Button variant="secondary" disabled={busy} onClick={() => exportFile("pdf")}>Export PDF</Button>{version.job_posting_id && <Button disabled={busy || version.approval_status !== "approved"} onClick={apply}>Apply with approved version</Button>}</div>}</Card></>}
    <p className="text-sm"><Link className="text-brand-700 underline" to="/applications">Track applications</Link></p>
  </main>
}
export default ResumeAILab
