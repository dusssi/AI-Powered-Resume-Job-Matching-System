import { useEffect, useRef, useState } from "react"
import { generateOptimizedResume } from "../services/api"

function formattingSignature(value = "") {
  return value
    .trim()
    .toLocaleLowerCase()
    .replace(/\s+/g, " ")
    .replace(/([a-z0-9])[,;:!?]+(?=\s|$)/g, "$1")
    .replace(/([a-z0-9])\.(?=\s|$)/g, "$1")
}

export default function ResumeGenerator({ context, sections, onApply }) {
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [applying, setApplying] = useState(false)
  const [error, setError] = useState("")
  const [scope, setScope] = useState("")
  const [action, setAction] = useState("Optimize for target JD")
  const [company, setCompany] = useState("")
  const proposalRefs = useRef({})
  const snapshot = JSON.stringify({ context, sections, scope, action, company })
  const latest = useRef(snapshot)
  useEffect(() => {
    latest.current = snapshot
  }, [snapshot])

  async function generate() {
    const requested = snapshot
    setBusy(true)
    setError("")
    try {
      const response = await generateOptimizedResume({
        ...context,
        scope,
        action,
        targetCompany: company,
      })
      if (latest.current === requested) {
        setResult({
          ...response,
          snapshot: requested,
          sections: response.sections.map(section => ({
            ...section,
            items: section.items.map(item => ({
              ...item,
              selected: true,
              confirmed: false,
            })),
          })),
        })
      }
    } catch (err) {
      if (latest.current === requested) setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  function edit(sectionIndex, itemIndex, values) {
    setResult(current => ({
      ...current,
      sections: current.sections.map((section, index) => {
        if (index !== sectionIndex) return section
        return {
          ...section,
          items: section.items.map((item, row) => {
            if (row !== itemIndex) return item
            if (!Object.hasOwn(values, "text")) return { ...item, ...values }

            const text = values.text
            const formattingOnly = formattingSignature(text) === formattingSignature(item.text)
            if (formattingOnly) return { ...item, text }

            const restoresOriginal = formattingSignature(text) === formattingSignature(item.original)
            return {
              ...item,
              text,
              requires_confirmation: !restoresOriginal,
              confirmed: false,
            }
          }),
        }
      }),
    }))
  }

  const stale = result && result.snapshot !== snapshot
  const selected = result?.sections.flatMap(section => section.items
    .filter(item => item.selected)) || []
  const pending = result?.sections.flatMap((section, sectionIndex) => section.items
    .map((item, itemIndex) => ({
      ...item,
      heading: section.heading,
      refKey: `${sectionIndex}:${itemIndex}`,
    }))
    .filter(item => item.selected && item.requires_confirmation && !item.confirmed)) || []
  const hasBlankProposal = selected.some(item => !item.text.trim())

  let disabledReason = ""
  if (applying) disabledReason = "Applying reviewed changes. Please wait."
  else if (stale) disabledReason = "This proposal is out of date. Generate again after the source, job, or draft changes."
  else if (!selected.length) disabledReason = "Select at least one proposal to apply."
  else if (hasBlankProposal) disabledReason = "Restore or remove every selected proposal with empty text."
  else if (pending.length) disabledReason = `Review and confirm the ${pending.length} pending factual confirmation${pending.length === 1 ? "" : "s"} before applying.`

  const canApply = !disabledReason

  function reviewPending() {
    const first = pending[0]
    if (!first) return
    const proposal = proposalRefs.current[first.refKey]
    proposal?.scrollIntoView?.({ behavior: "smooth", block: "center" })
    proposal?.focus?.({ preventScroll: true })
  }

  function confirmPending() {
    const pendingKeys = new Set(pending.map(item => item.refKey))
    setResult(current => ({
      ...current,
      sections: current.sections.map((section, sectionIndex) => ({
        ...section,
        items: section.items.map((item, itemIndex) => (
          pendingKeys.has(`${sectionIndex}:${itemIndex}`)
            ? { ...item, confirmed: true }
            : item
        )),
      })),
    }))
  }

  async function applyReviewed() {
    if (!canApply) return
    setApplying(true)
    setError("")
    try {
      const included = result.sections
        .map(section => ({
          ...section,
          items: section.items.filter(item => item.selected),
        }))
        .filter(section => section.items.length)
      await onApply(included, scope, result.header)
      setResult(null)
    } catch (err) {
      setError(err?.message || "Could not apply the reviewed changes. Your current draft has not been changed.")
    } finally {
      setApplying(false)
    }
  }

  return (
    <section aria-label="Generative resume builder" className="my-5 rounded-2xl border border-brand-300 bg-white p-5">
      <h3 className="text-lg font-semibold">AI-optimized resume</h3>
      <p className="my-2 text-sm text-ink-600">Generate a complete structured resume or rewrite one section using the configured external AI provider. Review citations and confirm the accuracy of semantic rewrites. Unconfirmed content cannot pass approval.</p>
      <div className="grid gap-3 sm:grid-cols-3">
        <label className="text-sm">Generation scope
          <select className="studio-control" value={scope} disabled={busy || applying} onChange={event => setScope(event.target.value)}>
            <option value="">Complete resume</option>
            {sections.map(section => <option key={section.heading}>{section.heading}</option>)}
          </select>
        </label>
        <label className="text-sm">Writing action
          <select className="studio-control" value={action} disabled={busy || applying} onChange={event => setAction(event.target.value)}>
            {["Optimize for target JD", "Rewrite professionally", "Make concise", "Expand with supported information", "Generate alternative wording"].map(value => <option key={value}>{value}</option>)}
          </select>
        </label>
        <label className="text-sm">Target company (optional)
          <input className="studio-control" value={company} maxLength={120} disabled={busy || applying} onChange={event => setCompany(event.target.value)} />
        </label>
      </div>
      <button
        type="button"
        className="mt-4 min-h-11 rounded-xl bg-brand-700 px-5 text-sm font-semibold text-white disabled:opacity-50"
        disabled={busy || applying || !context.sourceResumeId || (context.inputMode === "source_resume" && context.jobDescription.trim().length < 30)}
        onClick={generate}
      >
        {busy ? "Generating and validating resume..." : scope ? "Generate selected section" : "Generate AI-Optimized Resume"}
      </button>
      {error && <p role="alert" className="mt-3 text-sm text-rose-800">{error}</p>}
      {stale && <p role="status" className="mt-3">Your source, job or draft changed. Generate again before applying this proposal.</p>}
      {result && !stale && (
        <div className="mt-4 space-y-4">
          <p className="text-sm">{result.disclosure}</p>
          <p className="text-sm">{result.excluded.length} uncited claims excluded.</p>
          <p role="status" aria-live="polite" className="text-sm font-medium">
            Pending factual confirmations: {pending.length}
          </p>
          {result.sections.map((section, sectionIndex) => (
            <fieldset key={section.heading} className="rounded-xl border border-ink-200 p-4">
              <legend className="px-2 font-semibold">{section.heading}</legend>
              {section.items.map((item, itemIndex) => {
                const refKey = `${sectionIndex}:${itemIndex}`
                return (
                  <article
                    key={refKey}
                    ref={node => { proposalRefs.current[refKey] = node }}
                    tabIndex={-1}
                    className="mb-5 scroll-mt-24 focus:outline focus:outline-2 focus:outline-brand-700"
                  >
                    <label className="flex min-h-11 items-center gap-2 text-sm">
                      <input type="checkbox" checked={item.selected} disabled={applying} onChange={event => edit(sectionIndex, itemIndex, { selected: event.target.checked })} />
                      Include {section.heading} proposal {itemIndex + 1}
                    </label>
                    <label className="block text-sm font-semibold">
                      Generated {section.heading} proposal {itemIndex + 1}
                      <textarea
                        className="studio-control font-normal"
                        rows={3}
                        value={item.text}
                        disabled={applying}
                        onChange={event => edit(sectionIndex, itemIndex, { text: event.target.value })}
                      />
                    </label>
                    <details className="mt-2 rounded-lg bg-canvas px-3 py-2 text-sm">
                      <summary className="min-h-11 cursor-pointer py-3 font-semibold">Original supporting evidence</summary>
                      <p className="whitespace-pre-wrap pb-2">{item.original || "No original statement was supplied for this proposal."}</p>
                    </details>
                    <p className="my-2 text-xs">
                      {item.generation_status === "original_preserved"
                        ? "Original retained: the AI omitted this section or its proposed claims failed validation."
                        : item.requires_confirmation
                          ? "Semantic rewrite: confirm that the exact displayed statement is factually accurate."
                          : "Existing source-equivalence validation passed. No factual confirmation is needed."}
                    </p>
                    {item.requires_confirmation && (
                      <label className="flex min-h-11 items-center gap-2 text-sm">
                        <input type="checkbox" checked={item.confirmed} disabled={applying} onChange={event => edit(sectionIndex, itemIndex, { confirmed: event.target.checked })} />
                        I confirm every claim in {section.heading} proposal {itemIndex + 1} is accurate. Record my confirmation separately from source evidence.
                      </label>
                    )}
                  </article>
                )
              })}
            </fieldset>
          ))}
          {pending.length > 0 && (
            <section aria-label="Pending factual confirmations" className="rounded-xl border border-amber-300 bg-amber-50 p-4">
              <h4 className="font-semibold">Review the exact statements before confirming</h4>
              <ul className="my-2 list-disc space-y-2 pl-5 text-sm">
                {pending.map(item => <li key={item.refKey}><strong>{item.heading}:</strong> {item.text}</li>)}
              </ul>
              <button type="button" disabled={applying} onClick={confirmPending} className="min-h-11 rounded-lg bg-amber-900 px-4 text-sm font-semibold text-white disabled:opacity-50">
                Confirm these {pending.length} selected factual rewrite{pending.length === 1 ? "" : "s"}
              </button>
            </section>
          )}
          <div className="flex flex-wrap gap-3">
            <button type="button" disabled={!pending.length || applying} onClick={reviewPending} className="min-h-11 rounded-lg border border-ink-300 px-4 disabled:opacity-50">
              Review pending confirmations ({pending.length})
            </button>
            <button type="button" disabled={!canApply} className="min-h-11 rounded-lg bg-brand-700 px-4 text-white disabled:opacity-50" onClick={applyReviewed}>
              {applying ? "Applying reviewed changes..." : "Apply reviewed changes"}
            </button>
            <button type="button" disabled={applying} className="min-h-11 rounded-lg border border-ink-300 px-4 disabled:opacity-50" onClick={() => setResult(null)}>
              Reject generated content
            </button>
          </div>
          {disabledReason && <p role="status" className="text-sm text-ink-700">{disabledReason}</p>}
        </div>
      )}
    </section>
  )
}
