import { useEffect, useRef, useState } from "react"
import { analyzeResumeRequirements } from "../services/api"
import { requirementSnapshot } from "../utils/resumeRequirements"

const labels = { present: "Present", supported_not_mentioned: "Supported opportunity", ambiguous: "Needs manual review", not_evidenced: "No evidence found", missing: "Candidate confirmed this is missing", skipped: "Candidate skipped this requirement", currently_learning: "Currently learning" }

export default function ResumeRequirements({ context, sections, onConfirmFact, onAnalysis, resultOverride }) {
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [supportFacts, setSupportFacts] = useState({})
  const [confirmedNames, setConfirmedNames] = useState(new Set())
  const snapshot = requirementSnapshot(context, sections)
  const latest = useRef(snapshot)
  useEffect(() => { latest.current = snapshot }, [snapshot])
  const currentResult = resultOverride || result
  const stale = currentResult && currentResult.snapshot !== snapshot
  async function analyze() {
    const requested = snapshot
    setBusy(true); setError("")
    try {
      const data = await analyzeResumeRequirements(JSON.parse(requested))
      if (latest.current === requested) {
        const analyzed = { ...data, snapshot: requested }
        setResult(analyzed)
        onAnalysis?.(analyzed)
      }
    } catch (err) { if (latest.current === requested) setError(err.message) }
    finally { setBusy(false) }
  }
  function confirmRequirement(row, candidateStatus) {
    if (!onConfirmFact) return
    const supporting = (supportFacts[row.name] || "").trim()
    if (candidateStatus !== "missing" && candidateStatus !== "skipped" && supporting.length < 10) return
    const text = candidateStatus === "currently_learning"
      ? `Currently learning ${row.name}`
      : candidateStatus === "missing"
        ? `No verified ${row.name} experience`
        : candidateStatus === "skipped" ? `Skipped requirement: ${row.name}` : `${row.name}: ${supporting}`
    onConfirmFact({
      text,
      section: candidateStatus === "project_support" ? "Projects" : candidateStatus === "education_support" ? "Education" : "Skills & Interests",
      confirmed: true,
      origin: "manual",
      supporting_quotes: supporting ? [supporting] : [],
      candidate_status: candidateStatus,
    })
    setConfirmedNames((current) => new Set([...current, row.name]))
  }
  return <section aria-label="Job requirement coverage" className="rounded-xl border border-ink-200 bg-white p-5">
    <h3 className="font-semibold">Job terminology & evidence</h3>
    <p className="my-2 text-sm text-ink-600">Compare supported skill mentions using explicit aliases. This check does not determine years of experience, proficiency or whether you possess an unmentioned skill.</p>
    <button type="button" disabled={busy} onClick={analyze} className="min-h-11 rounded-lg border border-brand-700 px-4 text-sm font-semibold text-brand-800">{busy ? "Comparing evidence..." : "Analyze job requirements"}</button>
    {error && <p role="alert" className="mt-3 text-sm text-rose-800">{error}</p>}
    {stale && <p role="status" className="mt-3 text-sm">Draft or job changed. Analyze again for current coverage.</p>}
    {currentResult && !stale && <>
      <p className="mt-3 text-sm">Original keyword coverage: {currentResult.original_coverage.percent ?? "N/A"}{currentResult.original_coverage.percent != null ? "%" : ""}. Current visible supported coverage: {currentResult.current_coverage.percent ?? "N/A"}{currentResult.current_coverage.percent != null ? "%" : ""} ({currentResult.current_coverage.matched}/{currentResult.current_coverage.total} unique terms).</p>
      <ul className="mt-3 grid gap-3 md:grid-cols-2">{currentResult.requirements.map(row=><li key={row.name} className="rounded-lg border border-ink-200 p-3 text-sm">
        <h4 className="font-semibold">{row.name} <span className="font-normal">({row.importance})</span></h4><p className="mt-1 font-medium">{labels[row.status]}</p><p>{row.reason}</p>
        <details className="mt-2"><summary className="min-h-11 cursor-pointer py-3">Job excerpt and evidence</summary>{row.job_excerpts.map((text,i)=><blockquote key={i} className="mt-2">Job: {text}</blockquote>)}{row.evidence.map((item,i)=><p key={i} className="mt-2">{item.status === "user_confirmed" ? "Candidate-confirmed" : "Source wording"}: {item.text}</p>)}</details>
        {!["present","missing","skipped","currently_learning"].includes(row.status) && <div className="mt-3 border-t border-ink-200 pt-3">
          {confirmedNames.has(row.name) ? <p className="font-medium text-brand-800">Candidate response recorded. Re-run analysis to recalculate coverage.</p> : <>
            <label className="block text-xs font-semibold">Supporting factual statement
              <textarea aria-label={`Supporting statement for ${row.name}`} value={supportFacts[row.name] || ""} onChange={(event)=>setSupportFacts((current)=>({...current,[row.name]:event.target.value}))} className="studio-control mt-1" rows={3} placeholder="Project, employer, course or certification evidence" />
            </label>
            <div className="mt-2 flex flex-wrap gap-2">
              <button type="button" disabled={(supportFacts[row.name] || "").trim().length < 10} onClick={()=>confirmRequirement(row,"has_skill")} className="min-h-11 rounded-lg border border-brand-700 px-3 text-xs font-semibold">I have this skill</button>
              <button type="button" disabled={(supportFacts[row.name] || "").trim().length < 10} onClick={()=>confirmRequirement(row,"project_support")} className="min-h-11 rounded-lg border border-ink-300 px-3 text-xs">Add project evidence</button>
              <button type="button" disabled={(supportFacts[row.name] || "").trim().length < 10} onClick={()=>confirmRequirement(row,"education_support")} className="min-h-11 rounded-lg border border-ink-300 px-3 text-xs">Add education evidence</button>
              <button type="button" onClick={()=>confirmRequirement(row,"currently_learning")} className="min-h-11 rounded-lg border border-ink-300 px-3 text-xs">Currently learning</button>
              <button type="button" onClick={()=>confirmRequirement(row,"missing")} className="min-h-11 rounded-lg border border-ink-300 px-3 text-xs">I do not have this skill</button>
              <button type="button" onClick={()=>confirmRequirement(row,"skipped")} className="min-h-11 rounded-lg border border-ink-300 px-3 text-xs">Skip requirement</button>
            </div>
          </>}
        </div>}
      </li>)}</ul>
      {currentResult.semantic_status && <section className="mt-4 border-t border-ink-200 pt-4" aria-label="Semantic job requirements">
        <h4 className="font-semibold">AI-extracted job requirements</h4>
        <p className="mt-2 text-sm">These requirements are extracted from the job description and require manual evidence review. They do not increase your supported keyword score.</p>
        {currentResult.semantic_status === "unavailable" && <p role="status" className="mt-2 text-sm">AI analysis unavailable. The terminology report remains available.</p>}
        {currentResult.semantic_status === "no_valid_requirements" && <p role="status" className="mt-2 text-sm">No source-grounded semantic requirements returned.</p>}
        <ul className="mt-3 grid gap-3 md:grid-cols-2">{(currentResult.semantic_requirements || []).map(row => <li key={row.name} className="rounded-lg border border-ink-200 p-3 text-sm">
          <h5 className="font-semibold">{row.name}</h5>
          <p>{row.category.replaceAll("_", " ")} · {row.importance}</p>
          <blockquote className="mt-2">Job: {row.job_excerpt}</blockquote>
          <p className="mt-2 font-medium">{labels[row.status] || "Requires candidate review"}</p>
          {row.resume_evidence && <p className="mt-1">Resume evidence: {row.resume_evidence}</p>}
          {!["present","missing","skipped","currently_learning"].includes(row.status) && <div className="mt-3 border-t border-ink-200 pt-3">
            {confirmedNames.has(row.name) ? <p className="font-medium text-brand-800">Candidate response recorded. Re-run analysis to recalculate coverage.</p> : <>
              <label className="block text-xs font-semibold">Supporting factual statement
                <textarea aria-label={`Supporting statement for ${row.name}`} value={supportFacts[row.name] || ""} onChange={(event)=>setSupportFacts((current)=>({...current,[row.name]:event.target.value}))} className="studio-control mt-1" rows={3} />
              </label>
              <div className="mt-2 flex flex-wrap gap-2">
                <button type="button" disabled={(supportFacts[row.name] || "").trim().length < 10} onClick={()=>confirmRequirement(row,"has_skill")} className="min-h-11 rounded-lg border border-brand-700 px-3 text-xs">I have this skill</button>
                <button type="button" disabled={(supportFacts[row.name] || "").trim().length < 10} onClick={()=>confirmRequirement(row,"project_support")} className="min-h-11 rounded-lg border border-ink-300 px-3 text-xs">Add project evidence</button>
                <button type="button" disabled={(supportFacts[row.name] || "").trim().length < 10} onClick={()=>confirmRequirement(row,"education_support")} className="min-h-11 rounded-lg border border-ink-300 px-3 text-xs">Add education evidence</button>
                <button type="button" onClick={()=>confirmRequirement(row,"currently_learning")} className="min-h-11 rounded-lg border border-ink-300 px-3 text-xs">Currently learning</button>
                <button type="button" onClick={()=>confirmRequirement(row,"missing")} className="min-h-11 rounded-lg border border-ink-300 px-3 text-xs">I do not have this skill</button>
                <button type="button" onClick={()=>confirmRequirement(row,"skipped")} className="min-h-11 rounded-lg border border-ink-300 px-3 text-xs">Skip requirement</button>
              </div>
            </>}
          </div>}
        </li>)}</ul>
      </section>}
      <p className="mt-3 text-xs text-ink-600">{currentResult.methodology}</p>
      <p className="mt-2 text-sm">For genuine unrecorded qualifications, use Review and correct extracted fields to explicitly confirm supporting facts, then create a new draft. A job requirement alone is never evidence.</p>
    </>}
  </section>
}
