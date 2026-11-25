import { useEffect, useRef, useState } from "react"
import { analyzeResumeRequirements } from "../services/api"

const labels = { present: "Present", supported_not_mentioned: "Supported opportunity", ambiguous: "Needs manual review", not_evidenced: "No evidence found" }
export default function ResumeRequirements({ context, sections }) {
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const snapshot = JSON.stringify({ ...context, sections: sections.map(s=>({heading:s.heading,items:s.items.map(i=>({text:i.text}))})) })
  const latest = useRef(snapshot)
  useEffect(() => { latest.current = snapshot }, [snapshot])
  const stale = result && result.snapshot !== snapshot
  async function analyze() {
    const requested = snapshot
    setBusy(true); setError("")
    try {
      const data = await analyzeResumeRequirements(JSON.parse(requested))
      if (latest.current === requested) setResult({ ...data, snapshot: requested })
    } catch (err) { if (latest.current === requested) setError(err.message) }
    finally { setBusy(false) }
  }
  return <section aria-label="Job requirement coverage" className="rounded-xl border border-ink-200 bg-white p-5">
    <h3 className="font-semibold">Job terminology & evidence</h3>
    <p className="my-2 text-sm text-ink-600">Compare supported skill mentions using explicit aliases. This check does not determine years of experience, proficiency or whether you possess an unmentioned skill.</p>
    <button type="button" disabled={busy} onClick={analyze} className="min-h-11 rounded-lg border border-brand-700 px-4 text-sm font-semibold text-brand-800">{busy ? "Comparing evidence..." : "Analyze job requirements"}</button>
    {error && <p role="alert" className="mt-3 text-sm text-rose-800">{error}</p>}
    {stale && <p role="status" className="mt-3 text-sm">Draft or job changed. Analyze again for current coverage.</p>}
    {result && !stale && <>
      <p className="mt-3 text-sm">Original keyword coverage: {result.original_coverage.percent ?? "N/A"}{result.original_coverage.percent != null ? "%" : ""}. Current visible supported coverage: {result.current_coverage.percent ?? "N/A"}{result.current_coverage.percent != null ? "%" : ""} ({result.current_coverage.matched}/{result.current_coverage.total} unique terms).</p>
      <ul className="mt-3 grid gap-3 md:grid-cols-2">{result.requirements.map(row=><li key={row.name} className="rounded-lg border border-ink-200 p-3 text-sm">
        <h4 className="font-semibold">{row.name} <span className="font-normal">({row.importance})</span></h4><p className="mt-1 font-medium">{labels[row.status]}</p><p>{row.reason}</p>
        <details className="mt-2"><summary className="min-h-11 cursor-pointer py-3">Job excerpt and evidence</summary>{row.job_excerpts.map((text,i)=><blockquote key={i} className="mt-2">Job: {text}</blockquote>)}{row.evidence.map((item,i)=><p key={i} className="mt-2">{item.status === "user_confirmed" ? "Candidate-confirmed" : "Source wording"}: {item.text}</p>)}</details>
      </li>)}</ul>
      {result.semantic_status && <section className="mt-4 border-t border-ink-200 pt-4" aria-label="Semantic job requirements">
        <h4 className="font-semibold">AI-extracted job requirements</h4>
        <p className="mt-2 text-sm">These requirements are extracted from the job description and require manual evidence review. They do not increase your supported keyword score.</p>
        {result.semantic_status === "unavailable" && <p role="status" className="mt-2 text-sm">AI analysis unavailable. The terminology report remains available.</p>}
        {result.semantic_status === "no_valid_requirements" && <p role="status" className="mt-2 text-sm">No source-grounded semantic requirements returned.</p>}
        <ul className="mt-3 grid gap-3 md:grid-cols-2">{(result.semantic_requirements || []).map(row => <li key={row.name} className="rounded-lg border border-ink-200 p-3 text-sm">
          <h5 className="font-semibold">{row.name}</h5>
          <p>{row.category.replaceAll("_", " ")} · {row.importance}</p>
          <blockquote className="mt-2">{row.job_excerpt}</blockquote>
          <p className="mt-2">Needs manual evidence review</p>
        </li>)}</ul>
      </section>}
      <p className="mt-3 text-xs text-ink-600">{result.methodology}</p>
      <p className="mt-2 text-sm">For genuine unrecorded qualifications, use Review and correct extracted fields to explicitly confirm supporting facts, then create a new draft. A job requirement alone is never evidence.</p>
    </>}
  </section>
}
