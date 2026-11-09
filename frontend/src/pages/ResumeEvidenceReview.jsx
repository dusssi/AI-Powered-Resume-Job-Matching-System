import { useEffect, useMemo, useState } from "react"
import { Link, useParams } from "react-router-dom"
import Card from "../components/ui/Card"
import Button from "../components/ui/Button"
import {
  getResumeEvidence,
  retryResumeEvidenceExtraction,
  reviewResumeFact,
  resolveResumeConflict,
} from "../services/api"

const CATEGORY_LABELS = {
  summary: "Professional summary",
  skill: "Skills and technologies",
  experience: "Work experience",
  employer: "Employer names",
  job_title: "Job titles",
  employment_dates: "Employment dates",
  education: "Education and qualifications",
  project: "Projects",
  certification: "Certifications",
  achievement: "Achievements and outcomes",
}
const REVIEW_LABELS = {
  unreviewed: "Needs review",
  confirmed: "Candidate confirmed",
  corrected: "Candidate corrected",
  rejected: "Rejected by candidate",
  uncertain: "Marked uncertain",
}

function ResumeEvidenceReview() {
  const { resumeId } = useParams()
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")
  const [busy, setBusy] = useState("")
  const [notice, setNotice] = useState("")
  const [corrections, setCorrections] = useState({})
  const [conflictCorrections, setConflictCorrections] = useState({})

  async function load({ extractionRetry = false } = {}) {
    setLoading(true)
    setError("")
    try {
      const next = extractionRetry
        ? await retryResumeEvidenceExtraction(resumeId)
        : await getResumeEvidence(resumeId)
      setData(next)
      setNotice(extractionRetry ? "Extraction check completed. Your previous review decisions were preserved." : "")
    } catch (err) {
      setError(err.message || "Could not load parsed resume evidence.")
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let active = true
    getResumeEvidence(resumeId)
      .then((next) => { if (active) setData(next) })
      .catch((err) => { if (active) setError(err.message || "Could not load parsed resume evidence.") })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [resumeId])

  const grouped = useMemo(() => {
    const result = new Map()
    for (const fact of data?.facts || []) {
      const list = result.get(fact.category) || []
      list.push(fact)
      result.set(fact.category, list)
    }
    return result
  }, [data])

  async function updateFact(fact, action) {
    const correctedValue = corrections[fact.id]?.trim()
    if (action === "correct" && !correctedValue) {
      setError("Enter a corrected value before saving it.")
      return
    }
    const key = `fact:${fact.id}`
    setBusy(key); setError(""); setNotice("")
    try {
      const updated = await reviewResumeFact(fact.id, {
        action,
        expected_revision: fact.revision,
        ...(action === "correct" ? { corrected_value: correctedValue } : {}),
      })
      setData((current) => ({ ...current, facts: current.facts.map((item) => item.id === fact.id ? updated : item) }))
      setCorrections((current) => ({ ...current, [fact.id]: "" }))
      setNotice("Your review decision was saved.")
    } catch (err) {
      setError(err.message || "Could not save this review decision.")
    } finally { setBusy("") }
  }

  async function updateConflict(conflict, action, selectedValueIndex) {
    const correctedValue = conflictCorrections[conflict.id]?.trim()
    if (action === "correct" && !correctedValue) {
      setError("Enter the value you want to use before resolving this conflict.")
      return
    }
    const key = `conflict:${conflict.id}`
    setBusy(key); setError(""); setNotice("")
    try {
      const updated = await resolveResumeConflict(resumeId, conflict.id, {
        action,
        expected_revision: conflict.revision,
        ...(action === "retain_value" ? { selected_value_index: selectedValueIndex } : {}),
        ...(action === "correct" ? { corrected_value: correctedValue } : {}),
      })
      setData((current) => ({ ...current, conflicts: current.conflicts.map((item) => item.id === conflict.id ? updated : item) }))
      setNotice(action === "leave_unresolved" ? "Saved. This conflict remains unresolved and will remain flagged." : "Conflict decision saved; the original evidence and profile were not changed.")
    } catch (err) {
      setError(err.message || "Could not save this conflict decision.")
    } finally { setBusy("") }
  }

  if (loading) return <main className="mx-auto max-w-5xl px-4 py-8"><p role="status">Loading resume evidence…</p></main>
  if (error && !data) return <main className="mx-auto max-w-5xl space-y-4 px-4 py-8"><h1 className="text-2xl font-bold">Resume evidence review</h1><p role="alert">{error}</p><Button onClick={() => load()}>Retry</Button></main>
  if (!data) return null

  const progress = data.review_status
  const categories = [...grouped.keys()].sort((a, b) => (Object.keys(CATEGORY_LABELS).indexOf(a) + 1 || 999) - (Object.keys(CATEGORY_LABELS).indexOf(b) + 1 || 999))

  return <main className="mx-auto max-w-5xl space-y-5 px-4 py-8 sm:px-6">
    <header>
      <p className="text-sm font-medium uppercase tracking-wide text-ink-500">Resume evidence</p>
      <h1 className="mt-1 text-3xl font-bold text-ink-950">Review extracted facts</h1>
      <p className="mt-2 text-sm text-ink-600">{data.filename}. Confirm, correct, reject, or mark each item uncertain. Nothing is confirmed automatically. Your source PDF and earlier resume versions stay unchanged.</p>
    </header>
    {error && <p role="alert" className="rounded-lg bg-rose-50 p-3 text-rose-800">{error}</p>}
    {notice && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-emerald-800">{notice}</p>}
    <Card className="space-y-3 p-5">
      <h2 className="text-lg font-semibold">Review progress</h2>
      <p>{progress.reviewed_facts} of {progress.total_facts} facts reviewed · {progress.unreviewed_facts} still need review · {progress.unresolved_conflicts} conflicts unresolved</p>
      <p className="text-sm text-ink-600">{data.source_quality_message} Extraction confidence is unknown; a detected value is not proof that it is true.</p>
      <Button variant="secondary" disabled={busy !== ""} onClick={() => load({ extractionRetry: true })}>Retry extraction check</Button>
    </Card>

    {data.facts.length === 0 && <Card className="space-y-3 p-5"><p>No facts could be extracted. Review the original resume and add information through your profile if needed.</p></Card>}
    {categories.map((category) => <Card key={category} className="space-y-4 p-5">
      <h2 className="text-lg font-semibold">{CATEGORY_LABELS[category] || category}</h2>
      {grouped.get(category).map((fact) => <article key={fact.id} className="space-y-3 rounded-lg border border-ink-200 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="font-medium">{fact.effective_value || fact.extracted_value}</p>
          <span className="rounded-full bg-ink-50 px-3 py-1 text-xs">{REVIEW_LABELS[fact.review_status]}</span>
        </div>
        {fact.review_status === "corrected" && <p className="text-sm text-ink-600">Extracted text: {fact.extracted_value}</p>}
        <p className="text-xs text-ink-500">Extraction status: {fact.extraction_status} · Confidence: unknown, not factual verification</p>
        <details className="rounded bg-ink-50 p-3">
          <summary className="cursor-pointer text-sm font-medium">Inspect source evidence</summary>
          {fact.evidence_excerpt ? <blockquote className="mt-2 whitespace-pre-wrap border-l-2 border-ink-300 pl-3 text-sm">{fact.evidence_excerpt}</blockquote> : <p className="mt-2 text-sm text-amber-800">No usable source excerpt was found. Check the original PDF before confirming or correcting this item.</p>}
          <p className="mt-2 text-xs text-ink-500">{fact.page_number ? `PDF page ${fact.page_number}` : "Source page unknown"}</p>
        </details>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" disabled={busy !== ""} onClick={() => updateFact(fact, "confirm")}>Confirm</Button>
          <Button size="sm" variant="secondary" disabled={busy !== ""} onClick={() => updateFact(fact, "reject")}>Reject</Button>
          <Button size="sm" variant="secondary" disabled={busy !== ""} onClick={() => updateFact(fact, "uncertain")}>Mark uncertain</Button>
        </div>
        <label className="block text-sm font-medium">Correct this extracted value
          <input className="mt-1 block w-full rounded-lg border border-ink-200 p-2" value={corrections[fact.id] ?? (fact.review_status === "corrected" ? fact.corrected_value : "")} onChange={(event) => setCorrections((current) => ({ ...current, [fact.id]: event.target.value }))} maxLength={4000} aria-label={`Correct ${CATEGORY_LABELS[category] || category} fact`} />
        </label>
        <Button size="sm" variant="secondary" disabled={busy !== ""} onClick={() => updateFact(fact, "correct")}>Save correction</Button>
      </article>)}
    </Card>)}

    <section className="space-y-4" aria-labelledby="conflicts-heading">
      <h2 id="conflicts-heading" className="text-xl font-bold">Conflicts and unclear details</h2>
      {data.conflicts.length === 0 && <Card className="p-5"><p>No conflicts were detected by the conservative comparison rules. This does not prove the resume or profile is complete or correct.</p></Card>}
      {data.conflicts.map((conflict) => <Card key={conflict.id} className="space-y-4 p-5">
        <div><h3 className="font-semibold">{conflict.title}</h3><p className="text-xs text-ink-500">{conflict.conflict_type} · {conflict.resolution_status}</p></div>
        <div className="grid gap-3 md:grid-cols-2">{conflict.competing_values.map((value, index) => <div key={`${value.source}-${index}`} className="space-y-2 rounded border border-ink-200 p-3">
          <p className="text-xs font-semibold uppercase">{value.label} · {value.source === "candidate_profile" ? "candidate profile" : "resume evidence"}</p>
          <p className="whitespace-pre-wrap text-sm">{value.value}</p>
          {value.evidence_excerpt ? <details><summary className="cursor-pointer text-xs">Show supporting text</summary><blockquote className="mt-2 whitespace-pre-wrap border-l-2 pl-3 text-xs">{value.evidence_excerpt}</blockquote></details> : <p className="text-xs text-ink-500">No document excerpt attached to this value.</p>}
          {value.page_number && <p className="text-xs text-ink-500">PDF page {value.page_number}</p>}
          {conflict.resolution_status !== "resolved" && <Button size="sm" variant="secondary" disabled={busy !== ""} onClick={() => updateConflict(conflict, "retain_value", index)}>Retain this value</Button>}
        </div>)}</div>
        {conflict.resolution_status !== "resolved" && <>
          <label className="block text-sm font-medium">Use a corrected value
            <input className="mt-1 block w-full rounded-lg border border-ink-200 p-2" value={conflictCorrections[conflict.id] || ""} onChange={(event) => setConflictCorrections((current) => ({ ...current, [conflict.id]: event.target.value }))} maxLength={4000} />
          </label>
          <div className="flex flex-wrap gap-2"><Button size="sm" disabled={busy !== ""} onClick={() => updateConflict(conflict, "correct")}>Save corrected resolution</Button><Button size="sm" variant="secondary" disabled={busy !== ""} onClick={() => updateConflict(conflict, "leave_unresolved")}>Leave unresolved</Button></div>
        </>}
        {conflict.resolution && <p role="status" className="text-sm">Saved decision: {conflict.resolution.action}{conflict.resolution.corrected_value ? ` · ${conflict.resolution.corrected_value}` : ""}. Source values were preserved.</p>}
      </Card>)}
    </section>
    <div className="flex flex-wrap gap-3"><Link className="rounded-lg bg-brand-700 px-4 py-2 text-sm font-semibold text-white" to={`/resume-lab?resume_id=${data.resume_id}`}>Open Resume AI Lab</Link><Link className="rounded-lg border border-ink-300 px-4 py-2 text-sm font-semibold" to="/dashboard">Return to dashboard</Link></div>
  </main>
}

export default ResumeEvidenceReview
