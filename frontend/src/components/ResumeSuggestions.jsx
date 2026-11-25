import { useState } from "react"
import { requestResumeSuggestions } from "../services/api"

export default function ResumeSuggestions({ context, sections, onAccept, onReorder }) {
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [decisions, setDecisions] = useState({})
  async function generate() {
    setBusy(true); setError(""); setResult(null); setDecisions({})
    try { setResult(await requestResumeSuggestions({ ...context, sections: sections.map(s => ({ heading: s.heading, items: s.items.map(i => ({ text: i.text })) })) })) }
    catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  return <section className="rounded-2xl border border-brand-200 bg-gradient-to-br from-brand-50 to-white p-5" aria-label="AI improvement suggestions">
    <h3 className="font-semibold text-ink-950">AI editorial review</h3>
    <p className="my-2 text-sm text-ink-600">Ask the configured AI to improve summaries, experience, projects and skills for target-job relevance. Approved verb substitutions preserve your recorded qualifications; unsupported keywords are rejected.</p>
    <button type="button" disabled={busy} onClick={generate} className="min-h-11 rounded-lg bg-brand-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{busy ? "Reviewing evidence…" : "Generate AI suggestions"}</button>
    {error && <p role="alert" className="mt-3 text-sm text-rose-800">{error}</p>}
    {result && <><p className="mt-3 text-xs text-ink-600">{result.disclosure}</p><p role="status" className="mt-2 text-sm">{result.suggestions.length} validated suggestions. {result.rejected_count} unsupported or unchanged outputs discarded.</p>
      {result.suggestions.map(suggestion => {
        const [si, ii] = suggestion.id.split(":").map(Number)
        const stale = sections[si]?.items[ii]?.text !== suggestion.original
        return <article key={suggestion.id} className="mt-4 rounded-xl border border-ink-200 bg-white p-4">
          <h4 className="font-semibold">{suggestion.section}</h4>
          <div className="mt-2 grid gap-3 sm:grid-cols-2"><div><p className="text-xs font-semibold uppercase text-ink-600">Original</p><p className="whitespace-pre-wrap text-sm">{suggestion.original}</p></div><div><p className="text-xs font-semibold uppercase text-brand-700">AI improvement</p><p className="whitespace-pre-wrap text-sm">{suggestion.improved}</p></div></div>
          <p className="my-3 text-sm text-ink-600">Validation: {suggestion.reason}</p>
          <details className="mb-3 text-sm"><summary>Supporting source statements</summary><blockquote className="mt-2 whitespace-pre-wrap border-l-2 border-brand-300 pl-3">{suggestion.evidence}</blockquote></details>
          {decisions[suggestion.id] ? <p role="status">{decisions[suggestion.id]}</p> : stale ? <p>Draft changed; generate a fresh review.</p> : <div className="flex gap-3"><button type="button" className="min-h-11 rounded-lg bg-brand-700 px-4 text-sm text-white" onClick={() => { onAccept(si, ii, suggestion.improved); setDecisions(d => ({ ...d, [suggestion.id]: "Accepted — review and save your draft." })) }}>Accept suggestion</button><button type="button" className="min-h-11 rounded-lg border border-ink-300 px-4 text-sm" onClick={() => setDecisions(d => ({ ...d, [suggestion.id]: "Rejected — original retained." }))}>Reject suggestion</button></div>}
        </article>
      })}
      {result.organization && onReorder && <article className="mt-4 rounded-xl border border-ink-200 bg-white p-4">
        <h4 className="font-semibold">Job-specific section organization</h4>
        <p className="mt-2 text-sm">Original: {result.organization.original.join(' → ')}</p>
        <p className="mt-2 text-sm">Proposed: {result.organization.proposed.join(' → ')}</p>
        <p className="my-3 text-sm text-ink-600">{result.organization.reason}</p>
        {decisions.organization ? <p role="status">{decisions.organization}</p> : JSON.stringify(sections.map(s=>s.heading)) !== JSON.stringify(result.organization.original) ? <p>Section order changed; generate a fresh review.</p> : <div className="flex flex-wrap gap-3">
          <button type="button" className="min-h-11 rounded-lg bg-brand-700 px-4 text-sm text-white" onClick={()=>{onReorder(result.organization.proposed.map(heading=>sections.find(s=>s.heading===heading)));setDecisions(d=>({...d,organization:'Section order accepted. Review and save.'}))}}>Accept section order</button>
          <button type="button" className="min-h-11 rounded-lg border border-ink-300 px-4 text-sm" onClick={()=>setDecisions(d=>({...d,organization:'Section order rejected.'}))}>Reject section order</button>
        </div>}
      </article>}
      </>}
  </section>
}
