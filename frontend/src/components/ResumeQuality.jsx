import { useMemo } from 'react'

export default function ResumeQuality({ sections, analysis, design, requirements }) {
  const present = useMemo(() => sections.filter(s => s.items.some(i => i.text.trim())).map(s => s.heading.toLowerCase()), [sections])
  const expected = ['summary', 'education', 'experience', 'skills']
  const missing = expected.filter(key => !present.some(h => h.includes(key)))
  const dimensions = analysis?.dimensions || {}
  return <section aria-label="Resume quality guidance" className="rounded-xl border border-brand-200 bg-brand-50 p-5">
    <h3 className="font-semibold">Resume quality & ATS guidance</h3>
    <p className="mt-2 text-sm">{expected.length - missing.length} of {expected.length} common sections populated. {missing.length ? `Consider reviewing: ${missing.join(', ')}.` : 'All common sections contain text.'} Only include sections supported by your experience.</p>
    <p className="mt-2 text-sm">Single-column reading order and selectable PDF text support automated parsing. {design?.hidden_sections?.length || 0} sections hidden from export. Check the server preview for page breaks and formatting.</p>
    {requirements && <p className="mt-3 text-sm"><strong>Current visible supported job-term coverage:</strong> {requirements.current_coverage.percent ?? "N/A"}{requirements.current_coverage.percent != null ? "%" : ""} ({requirements.current_coverage.matched}/{requirements.current_coverage.total} unique terms).</p>}
    {analysis && <div className="mt-3 grid gap-3 text-sm sm:grid-cols-2"><p><strong>Original source keyword matches:</strong> {(dimensions.job_keywords?.matched || []).join(', ') || 'None detected'}</p><p><strong>Original source missing requirement terms:</strong> {(dimensions.required_terms?.missing || []).join(', ') || 'None detected by literal comparison'}</p></div>}
    <p className="mt-3 text-xs text-ink-600">This is a completeness checklist and literal comparison of the original source with the job, not a verified employer ATS score. Missing terms must never be added as qualifications without evidence.</p>
  </section>
}
