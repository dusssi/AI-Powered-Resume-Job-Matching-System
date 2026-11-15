import { useEffect, useState } from "react"
import { analyzeJobDescription, analyzeSkillGap, getResumeEvidence } from "../../services/api"

/**
 * Analysis + review panel for a pasted job description (Resume AI Lab).
 *
 * Everything shown here is produced deterministically on the server — no LLM
 * call is made — and nothing is saved to the candidate's profile or resume.
 * The candidate reviews (and may edit) the detected skill lists; the edited
 * lists, not the raw analysis, drive the skill-gap report.
 */

function parseReviewedList(text) {
  const seen = new Set()
  const out = []
  for (const raw of String(text ?? "").split(/[\n,;]+/)) {
    const value = raw.trim()
    if (!value) continue
    const key = value.toLowerCase()
    if (seen.has(key)) continue
    seen.add(key)
    out.push(value)
  }
  return out
}

function formatList(list) {
  return (list ?? []).join("\n")
}

const EMPTY_REVIEW = { required: "", preferred: "", contextual: "" }

function ReviewedListEditor({ id, label, value, onChange, hint }) {
  return (
    <label htmlFor={id} className="block min-w-0 text-sm font-medium text-ink-700">
      {label}
      <textarea
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        rows={4}
        spellCheck="false"
        className="mt-1 w-full rounded-lg border border-ink-200 px-3 py-2 font-mono text-xs"
      />
      {hint && <span className="mt-1 block text-xs font-normal text-ink-500">{hint}</span>}
    </label>
  )
}

function EvidenceDots({ evidence }) {
  if (!evidence?.length) return null
  return (
    <ul className="mt-1 space-y-0.5">
      {evidence.slice(0, 2).map((entry, index) => (
        <li key={`${entry.source_type}-${index}`} className="text-[11px] leading-4 text-ink-500">
          <span className="font-medium">{entry.source_label ?? entry.source_type}:</span>{" "}
          {entry.excerpt}
        </li>
      ))}
    </ul>
  )
}

function GapItem({ item, tone }) {
  const established = item.match_status === "verified"
  return (
    <li className="rounded-lg border border-ink-200 bg-white p-2.5 text-sm">
      <div className="flex items-center justify-between gap-2">
        <span className="break-words font-medium text-ink-900">{item.name}</span>
        {established
          ? <span className="shrink-0 rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-emerald-800">verified</span>
          : <span className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${tone === "amber" ? "bg-amber-100 text-amber-900" : "bg-ink-100 text-ink-700"}`}>
              {item.requirement_type === "preferred" ? "preferred" : "missing"}
            </span>}
      </div>
      <EvidenceDots evidence={item.candidate_evidence} />
      {!established && (
        <p className="mt-1 text-[11px] leading-4 text-ink-600">{item.suggested_learning_action}</p>
      )}
    </li>
  )
}

function GapList({ title, items, tone, emptyNote }) {
  return (
    <section aria-label={title}>
      <h5 className="text-xs font-semibold uppercase tracking-wide text-ink-600">
        {title} <span className="text-ink-400">({items.length})</span>
      </h5>
      {items.length === 0
        ? <p className="mt-2 text-xs text-ink-500">{emptyNote}</p>
        : <ul className="mt-2 space-y-2">{items.map((item) => <GapItem key={item.name} item={item} tone={tone} />)}</ul>}
    </section>
  )
}

function SkillGapReport({ gap }) {
  const { counts } = gap
  return (
    <div className="mt-4 rounded-xl border border-ink-200 bg-canvas p-4" aria-label="Skill gap report" data-testid="skill-gap-report">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="text-sm font-semibold text-ink-950">Skill gap — verified evidence only</h4>
        <span className="rounded-full bg-ink-100 px-3 py-1 text-[11px] font-medium text-ink-700">
          Source: {gap.requirement_source === "candidate_reviewed" ? "your reviewed lists" : "job description"}
        </span>
      </div>
      <p className="mt-1 text-xs text-ink-600">
        {counts.verified_matching} verified · {counts.missing_required} missing required · {counts.preferred_not_established} preferred not established · {counts.contextual} contextual
      </p>
      <div className="mt-3 grid gap-4 lg:grid-cols-3">
        <GapList title="Verified in your evidence" items={gap.verified_matching} tone="emerald"
          emptyNote="Nothing detected in your profile or source resume yet." />
        <GapList title="Required — not in evidence" items={gap.missing_required} tone="amber"
          emptyNote="Every required skill has evidence." />
        <GapList title="Preferred — not established" items={gap.preferred_not_established} tone="neutral"
          emptyNote="No unmet preferred requirements." />
      </div>
      {gap.contextual_skills?.length > 0 && (
        <details className="mt-3 text-xs text-ink-600">
          <summary className="cursor-pointer font-medium text-ink-700">Contextual mentions ({gap.contextual_skills.length})</summary>
          <ul className="mt-2 space-y-1 pl-4">
            {gap.contextual_skills.map((item) => (
              <li key={item.name}>{item.name} — {item.match_status === "verified" ? "evidence found" : "no evidence recorded"}</li>
            ))}
          </ul>
        </details>
      )}
      <p className="mt-3 text-[11px] leading-4 text-ink-500">{gap.verification_note}</p>
      <p className="mt-1 text-[11px] leading-4 text-ink-500">{gap.learning_actions_note}</p>
    </div>
  )
}

function EvidenceInventory({ sourceResumeId, open }) {
  const [state, setState] = useState({ error: "", report: null })

  useEffect(() => {
    if (!open) return undefined
    let active = true
    getResumeEvidence({ sourceResumeId })
      .then((report) => { if (active) setState({ error: "", report }) })
      .catch((err) => { if (active) setState({ error: err.message || "Could not load the evidence inventory.", report: null }) })
    return () => { active = false }
  }, [open, sourceResumeId])

  if (!open) return null
  const loading = !state.report && !state.error
  if (loading) return <p role="status" className="mt-3 text-xs text-ink-600">Loading evidence inventory…</p>
  if (state.error) return <p role="alert" className="mt-3 text-xs text-red-700">{state.error}</p>

  const { report } = state
  return (
    <div className="mt-3 rounded-lg border border-ink-200 bg-white p-3 text-xs text-ink-700" data-testid="evidence-inventory">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <strong className="text-ink-900">Evidence inventory</strong>
        <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${report.summary_ready ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-900"}`}>
          {report.summary_ready ? "Summary evidence ready" : "Needs more evidence"}
        </span>
      </div>
      <p className="mt-1 text-ink-600">
        {Object.entries(report.counts ?? {}).map(([key, value]) => `${key.replaceAll("_", " ")}: ${value}`).join(" · ")}
      </p>
      {(report.missing ?? []).length > 0 && (
        <ul className="mt-2 list-disc space-y-1 pl-4 text-amber-900">
          {report.missing.map((entry) => <li key={entry.section}><span className="font-semibold">{entry.section}:</span> {entry.detail}</li>)}
        </ul>
      )}
      {(report.conflicts ?? []).length > 0 && (
        <ul className="mt-2 list-disc space-y-1 pl-4 text-ink-600">
          {report.conflicts.slice(0, 4).map((conflict, index) => (
            <li key={`${conflict.category}-${index}`}><span className="font-semibold">{conflict.category}:</span> {conflict.detail}</li>
          ))}
        </ul>
      )}
      <p className="mt-2 text-[11px] text-ink-500">Conflicts are reported, never resolved automatically. You decide which source is right.</p>
    </div>
  )
}

export default function JdAnalysisPanel({ sourceResumeId, jobDescription }) {
  const [analysis, setAnalysis] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")
  const [reviewed, setReviewed] = useState(EMPTY_REVIEW)
  const [gap, setGap] = useState(null)
  const [gapLoading, setGapLoading] = useState(false)
  const [gapError, setGapError] = useState("")
  const [evidenceOpen, setEvidenceOpen] = useState(false)

  const canAnalyze = Boolean(sourceResumeId) && jobDescription.trim().length >= 30

  async function handleAnalyze() {
    setLoading(true)
    setError("")
    try {
      const result = await analyzeJobDescription({ sourceResumeId, jobDescription })
      setAnalysis(result)
      setReviewed({
        required: formatList(result.required_skills),
        preferred: formatList(result.preferred_skills),
        contextual: formatList(result.contextual_skills),
      })
      setGap(null)
      setGapError("")
    } catch (err) {
      setError(err.message || "Could not analyse the job description.")
    } finally {
      setLoading(false)
    }
  }

  async function handleSkillGap() {
    setGapLoading(true)
    setGapError("")
    try {
      const result = await analyzeSkillGap({
        sourceResumeId,
        jobDescription,
        requiredSkills: parseReviewedList(reviewed.required),
        preferredSkills: parseReviewedList(reviewed.preferred),
        contextualSkills: parseReviewedList(reviewed.contextual),
      })
      setGap(result)
    } catch (err) {
      setGapError(err.message || "Could not check your evidence against this job.")
    } finally {
      setGapLoading(false)
    }
  }

  const resetReviewed = () => {
    if (!analysis) return
    setReviewed({
      required: formatList(analysis.required_skills),
      preferred: formatList(analysis.preferred_skills),
      contextual: formatList(analysis.contextual_skills),
    })
    setGap(null)
  }

  return (
    <section aria-labelledby="jd-analysis-title" className="mt-5 rounded-xl border border-brand-200 bg-brand-50/50 p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="max-w-xl">
          <h3 id="jd-analysis-title" className="font-semibold text-ink-950">Job description analysis</h3>
          <p className="mt-1 text-xs leading-5 text-ink-600">
            Deterministic analysis of the pasted description — no AI rewriting, no invented facts.
            Review and edit the skill lists; your edited lists drive the gap report.
          </p>
        </div>
        <button type="button" onClick={handleAnalyze} disabled={!canAnalyze || loading}
          className="min-h-11 rounded-xl border border-brand-300 bg-white px-4 py-2 text-sm font-semibold text-brand-800 disabled:opacity-50">
          {loading ? "Analysing…" : analysis ? "Re-analyse job description" : "Analyse job description"}
        </button>
      </div>

      {error && <p role="alert" className="mt-3 text-sm text-red-700">{error}</p>}

      {analysis && (
        <div className="mt-4 space-y-4">
          <dl className="grid gap-2 text-xs text-ink-700 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-lg border border-ink-200 bg-white p-2.5">
              <dt className="font-semibold uppercase tracking-wide text-ink-500">Detected title</dt>
              <dd className="mt-0.5">{analysis.title ?? "not detected"}</dd>
            </div>
            <div className="rounded-lg border border-ink-200 bg-white p-2.5">
              <dt className="font-semibold uppercase tracking-wide text-ink-500">Company</dt>
              <dd className="mt-0.5">{analysis.company ?? "not detected"}</dd>
            </div>
            <div className="rounded-lg border border-ink-200 bg-white p-2.5">
              <dt className="font-semibold uppercase tracking-wide text-ink-500">Location</dt>
              <dd className="mt-0.5">{analysis.location ?? "not detected"}</dd>
            </div>
            <div className="rounded-lg border border-ink-200 bg-white p-2.5">
              <dt className="font-semibold uppercase tracking-wide text-ink-500">Experience</dt>
              <dd className="mt-0.5">
                {analysis.experience_level ?? "level not detected"}
                {analysis.min_experience_years != null ? ` · ${analysis.min_experience_years}+ years` : ""}
              </dd>
            </div>
          </dl>

          {analysis.confidence_notes?.length > 0 && (
            <ul role="note" className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs leading-5 text-amber-900">
              {analysis.confidence_notes.map((note, index) => <li key={index}>Note: {note}</li>)}
            </ul>
          )}

          {analysis.responsibilities?.length > 0 && (
            <details className="text-xs text-ink-700">
              <summary className="cursor-pointer font-medium text-ink-800">Responsibilities detected ({analysis.responsibilities.length})</summary>
              <ul className="mt-2 list-disc space-y-1 pl-5">{analysis.responsibilities.map((line, index) => <li key={index}>{line}</li>)}</ul>
            </details>
          )}

          {analysis.education_requirements?.length > 0 && (
            <p className="text-xs text-ink-600">
              <span className="font-semibold text-ink-800">Education requirements:</span>{" "}
              {analysis.education_requirements.join(" · ")}
            </p>
          )}

          <div className="grid gap-3 md:grid-cols-3">
            <ReviewedListEditor id="jd-required-skills" label="Required skills (edit me)" value={reviewed.required}
              onChange={(value) => { setReviewed((previous) => ({ ...previous, required: value })); setGap(null) }} />
            <ReviewedListEditor id="jd-preferred-skills" label="Preferred skills (edit me)" value={reviewed.preferred}
              onChange={(value) => { setReviewed((previous) => ({ ...previous, preferred: value })); setGap(null) }} />
            <ReviewedListEditor id="jd-contextual-skills" label="Contextual skills (edit me)" value={reviewed.contextual}
              onChange={(value) => { setReviewed((previous) => ({ ...previous, contextual: value })); setGap(null) }}
              hint="Detected in the description but outside requirement-like sections." />
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button type="button" onClick={handleSkillGap} disabled={gapLoading}
              className="min-h-11 rounded-xl bg-brand-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">
              {gapLoading ? "Checking evidence…" : "Check my evidence against this job"}
            </button>
            <button type="button" onClick={resetReviewed} className="min-h-11 rounded-xl border border-ink-300 px-4 py-2 text-sm font-medium text-ink-800">
              Reset to detected lists
            </button>
          </div>
          {gapError && <p role="alert" className="text-sm text-red-700">{gapError}</p>}
          {gap && <SkillGapReport gap={gap} />}
        </div>
      )}

      <div className="mt-3 border-t border-brand-100 pt-3">
        <button type="button" onClick={() => setEvidenceOpen((value) => !value)}
          className="text-xs font-semibold text-brand-800 underline-offset-2 hover:underline"
          aria-expanded={evidenceOpen}>
          {evidenceOpen ? "Hide evidence inventory" : "Show evidence inventory"}
        </button>
        <EvidenceInventory key={sourceResumeId} sourceResumeId={sourceResumeId} open={evidenceOpen} />
      </div>
    </section>
  )
}
