import { useEffect, useMemo, useRef, useState } from "react"
import { Link, useSearchParams } from "react-router-dom"
import Card from "../components/ui/Card"
import Button from "../components/ui/Button"
import { getMyResumes, getResumeEvidence, listResumeVersions, previewResumeDraft, saveResumeVersion, approveResumeVersion, downloadResumeVersion, submitCandidateApplication, getResumeExportQuality } from "../services/api"

function ResumeAILab() {
  const [params] = useSearchParams()
  const resumeIdParam = params.get("resume_id")
  const externalJobId = params.get("external_job_id")
  const postingId = params.get("job_posting_id")
  const target = useMemo(() => ({ ...(externalJobId ? { external_job_id: externalJobId } : {}), ...(postingId ? { job_posting_id: Number(postingId) } : {}) }), [externalJobId, postingId])
  const hasExistingTarget = Boolean(externalJobId || postingId)
  const [resumes, setResumes] = useState([])
  const [resumeId, setResumeId] = useState(resumeIdParam || "")
  const [targetMode, setTargetMode] = useState(postingId ? "job_posting" : externalJobId ? "external_job" : "role")
  const [targetRole, setTargetRole] = useState("")
  const [jobDescription, setJobDescription] = useState("")
  const [loadedTarget, setLoadedTarget] = useState(null)
  const [draft, setDraft] = useState(null)
  const [version, setVersion] = useState(null)
  const [versions, setVersions] = useState([])
  const [versionsLoading, setVersionsLoading] = useState(Boolean(resumeIdParam))
  const [versionsError, setVersionsError] = useState("")
  const historyRequestId = useRef(0)
  const [evidenceReview, setEvidenceReview] = useState(null)
  const [variantName, setVariantName] = useState("Job-specific draft")
  const [compareVersionId, setCompareVersionId] = useState("")
  const [qualityReport, setQualityReport] = useState(null)
  const [qualityLoading, setQualityLoading] = useState("")
  const [confirmReviewed, setConfirmReviewed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")

  useEffect(() => {
    getMyResumes()
      .then((response) => {
        const rows = Array.isArray(response)
          ? response
          : Array.isArray(response?.resumes)
            ? response.resumes
            : []
        setResumes(rows)
        if (!resumeIdParam && rows.length) {
          const firstResumeId = rows[0].resume_id ?? rows[0].id
          if (firstResumeId != null) {
            setResumeId(String(firstResumeId))
            setVersionsLoading(true)
          }
        }
      })
      .catch((e) => setError(e.message || "Could not load your resumes."))
  }, [resumeIdParam])

  useEffect(() => {
    if (!resumeId) return undefined
    let active = true
    const requestId = ++historyRequestId.current
    listResumeVersions(Number(resumeId))
      .then((rows) => { if (active && requestId === historyRequestId.current) setVersions(Array.isArray(rows) ? rows : []) })
      .catch((e) => { if (active && requestId === historyRequestId.current) { setVersions([]); setVersionsError(e.message || "Could not load resume version history.") } })
      .finally(() => { if (active && requestId === historyRequestId.current) setVersionsLoading(false) })
    return () => { active = false; historyRequestId.current += 1 }
  }, [resumeId])

  useEffect(() => {
    if (!resumeId) return undefined
    let active = true
    getResumeEvidence(Number(resumeId))
      .then((review) => { if (active) setEvidenceReview(review) })
      .catch(() => { if (active) setEvidenceReview(null) })
    return () => { active = false }
  }, [resumeId])

  function retryVersions() {
    if (!resumeId) return
    setVersionsLoading(true)
    setVersionsError("")
    const requestId = ++historyRequestId.current
    listResumeVersions(Number(resumeId))
      .then((rows) => { if (requestId === historyRequestId.current) setVersions(Array.isArray(rows) ? rows : []) })
      .catch((e) => { if (requestId === historyRequestId.current) { setVersions([]); setVersionsError(e.message || "Could not load resume version history.") } })
      .finally(() => { if (requestId === historyRequestId.current) setVersionsLoading(false) })
  }

  const sections = draft?.sections || []
  function editItem(sectionIndex, itemIndex, text) {
    setDraft((current) => ({ ...current, sections: current.sections.map((section, si) => si !== sectionIndex ? section : { ...section, items: section.items.map((item, ii) => ii === itemIndex ? { ...item, text } : item) }) }))
  }
  async function run(action) {
    setBusy(true); setError(""); setNotice("")
    try { await action() } catch (e) { setError(e.message || "The request could not be completed.") } finally { setBusy(false) }
  }
  function requestBody() {
    if (loadedTarget) return { ...loadedTarget, source_resume_id: Number(resumeId) }
    if (targetMode === "role" || targetMode === "description") {
      return {
        source_resume_id: Number(resumeId),
        target_mode: targetMode,
        target_role: targetRole.trim(),
        ...(targetMode === "description" ? { job_description: jobDescription.trim() } : {}),
      }
    }
    return { source_resume_id: Number(resumeId), target_mode: targetMode, ...target }
  }
  function save() { return run(async () => { const saved = await saveResumeVersion({ ...requestBody(), variant_name: variantName.trim(), sections: sections.map(({ heading, items }) => ({ heading, items: items.map(({ text }) => ({ text })) })) }); setVersion(saved); setVersions((current) => [saved, ...current.filter((item) => item.id !== saved.id)]); setNotice(`Saved version ${saved.version_number}. Original resume remains unchanged.`) }) }
  function approve() { if (!version) return; return run(async () => { const saved = await approveResumeVersion(version.id, confirmReviewed); setVersion(saved); setNotice("This resume version is approved and ready to apply.") }) }
  function exportFile(format) { if (!version) return; return run(async () => { const blob = await downloadResumeVersion(version.id, format); const url = URL.createObjectURL(blob); const anchor = document.createElement("a"); anchor.href = url; anchor.download = `resume-version-${version.id}.${format}`; anchor.click(); URL.revokeObjectURL(url) }) }
  async function reviewQuality(saved, format) {
    const key = `${saved.id}:${format}`
    setQualityLoading(key)
    setQualityReport(null)
    setError("")
    try {
      const report = await getResumeExportQuality(saved.id, format)
      setQualityReport(report)
    } catch (e) {
      setError(e.message || "Could not inspect this export.")
    } finally {
      setQualityLoading("")
    }
  }
  function loadVersion(saved) {
    setVersion(saved)
    const mode = saved.target_mode || (saved.job_posting_id ? "job_posting" : "external_job")
    setTargetMode(mode)
    setTargetRole(saved.target_role || saved.job_title || "")
    setJobDescription(saved.job_description || "")
    setLoadedTarget({
      target_mode: mode,
      ...(saved.job_posting_id ? { job_posting_id: saved.job_posting_id } : {}),
      ...(saved.external_job_id ? { external_job_id: saved.external_job_id } : {}),
      ...(mode === "role" || mode === "description" ? {
        target_role: saved.target_role || saved.job_title,
        ...(mode === "description" ? { job_description: saved.job_description || "" } : {}),
      } : {}),
    })
    setVariantName(saved.variant_name || "Job-specific draft")
    setConfirmReviewed(Boolean(saved.review_confirmed))
    setDraft({
      sections: saved.content?.sections || [],
      analysis: saved.analysis?.optimized || saved.analysis?.original || {},
      unsupported_count: saved.content?.unsupported_count || 0,
      review_count: saved.content?.review_count || 0,
      unsupported_claims: [],
      review_claims: [],
    })
    setNotice(`Loaded saved version ${saved.version_number}. Saving edits will create a new immutable version.`)
  }
  const comparedVersion = versions.find((item) => String(item.id) === compareVersionId)
  function snapshotText(saved) {
    return (saved?.content?.sections || [])
      .map((section) => `${section.heading}\n${(section.items || []).map((item) => item.text).join("\n")}`)
      .join("\n\n")
  }
  function apply() { if (!version) return; return run(async () => { await submitCandidateApplication(version.id); setNotice("Application added to your tracker. Track its status in Applications.") }) }

  return <main className="mx-auto max-w-5xl space-y-5 px-4 py-8 sm:px-6">
    <header><p className="text-sm font-medium uppercase tracking-wide text-ink-500">CareerMatch AI</p><h1 className="mt-1 text-3xl font-bold text-ink-950">Resume AI Lab</h1><p className="mt-2 text-sm text-ink-600">Review a source-based draft, save an immutable version, approve it yourself, then export or apply. Drafting uses a deterministic template grounded in your resume and profile evidence; it does not use a generative model to rewrite facts.</p></header>
    {error && <p role="alert" className="rounded-lg bg-rose-50 p-3 text-rose-800">{error}</p>}{notice && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-emerald-800">{notice}</p>}
    {evidenceReview?.resume_id === Number(resumeId) && <Card className="border-amber-200 bg-amber-50 p-4"><h2 className="font-semibold">Source evidence review</h2><p className="mt-1 text-sm">{evidenceReview.review_status.unreviewed_facts} source facts remain unreviewed; {evidenceReview.review_status.unresolved_conflicts} conflicts remain unresolved. Unreviewed facts are not candidate-confirmed.</p><Link className="mt-2 inline-block text-sm font-medium text-brand-700 underline" to={`/resume-evidence/${resumeId}`}>Review parsed facts and conflicts</Link></Card>}
    <Card className="space-y-4 p-5">
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="text-sm font-medium">Source resume
          <select className="mt-1 block w-full rounded-lg border p-2" value={resumeId} onChange={(e) => { const nextResumeId = e.target.value; setResumeId(nextResumeId); setVersions([]); setVersionsError(""); setVersionsLoading(Boolean(nextResumeId)); setCompareVersionId(""); setDraft(null); setVersion(null); setLoadedTarget(null); setQualityReport(null) }}>
            <option value="">Select resume</option>
            {resumes.map((resume) => {
              const id = resume.resume_id ?? resume.id
              const filename = resume.original_filename || resume.filename
              return <option key={id} value={id}>{filename || `Resume ${id}`}</option>
            })}
          </select>
        </label>
        <label className="text-sm font-medium">Draft target
          <select aria-label="Draft target" className="mt-1 block w-full rounded-lg border p-2" value={targetMode} onChange={(e) => { setTargetMode(e.target.value); setLoadedTarget(null); setDraft(null); setVersion(null) }}>
            {hasExistingTarget && <option value={postingId ? "job_posting" : "external_job"}>{postingId ? `Recruiter posting #${postingId}` : `Matched job ${externalJobId}`}</option>}
            {loadedTarget && !hasExistingTarget && (targetMode === "job_posting" || targetMode === "external_job") && <option value={targetMode}>{targetMode === "job_posting" ? "Saved recruiter posting" : "Saved matched job"}</option>}
            <option value="role">Role only</option>
            <option value="description">Pasted job description</option>
          </select>
        </label>
      </div>
      {(targetMode === "role" || targetMode === "description") && <label className="block text-sm font-medium">Target role or domain
        <input aria-label="Target role or domain" className="mt-1 block w-full rounded-lg border p-2" value={targetRole} maxLength={120} onChange={(e) => { setTargetRole(e.target.value); setLoadedTarget(null) }} placeholder="For example, Data Analyst" />
      </label>}
      {targetMode === "description" && <label className="block text-sm font-medium">Job description
        <textarea aria-label="Job description" className="mt-1 min-h-40 w-full rounded-lg border p-3" value={jobDescription} maxLength={20000} onChange={(e) => { setJobDescription(e.target.value); setLoadedTarget(null) }} placeholder="Paste the job description (30 to 20,000 characters)." />
        <span className="mt-1 block text-xs text-ink-500">{jobDescription.length}/20,000 characters; at least 30 are required.</span>
      </label>}
      {(targetMode === "job_posting" || targetMode === "external_job") && <p className="text-sm text-ink-600">Selected existing job: {loadedTarget ? version?.job_title : externalJobId || (postingId ? `Recruiter posting #${postingId}` : "Not selected")}</p>}
      <label className="block text-sm font-medium">Variant name
        <input className="mt-1 block w-full rounded-lg border p-2" value={variantName} maxLength={80} onChange={(e) => setVariantName(e.target.value)} />
      </label>
      <Button disabled={busy || !resumeId || !variantName.trim() || ((targetMode === "role" || targetMode === "description") && !targetRole.trim()) || (targetMode === "description" && jobDescription.trim().length < 30) || ((targetMode === "job_posting" || targetMode === "external_job") && !loadedTarget && !hasExistingTarget)} onClick={() => run(async () => { const data = await previewResumeDraft(requestBody()); setDraft(data); setVersion(null); setConfirmReviewed(false); setNotice("Draft generated. Review every statement and edit as needed.") })}>{busy ? "Working…" : "Analyze and generate draft"}</Button>
    </Card>
    {draft && <>{draft.manual_review_required && <Card className="border-amber-300 bg-amber-50 p-5" role="note"><h2 className="font-semibold text-amber-950">Role-based draft requires manual review</h2><p className="mt-1 text-sm text-amber-900">This deterministic baseline only reorganizes source resume and profile evidence. It does not infer role requirements or rewrite facts.</p>{draft.role_suggestions?.map((suggestion, index) => <p key={index} className="mt-2 text-sm text-amber-900">Unverified suggestion: {suggestion.text}</p>)}</Card>}<Card className="p-5"><h2 className="text-lg font-semibold">ATS-style comparison</h2><p className="mt-1 text-3xl font-bold text-brand-700">Original {draft.analysis?.overall_score ?? "—"}/100</p><p className="text-xs text-ink-500">Deterministic text comparison, not a proprietary ATS score or factual verification.</p><div className="mt-4 grid gap-3 sm:grid-cols-2">{Object.entries(draft.analysis?.dimensions || {}).map(([name, dim]) => <div key={name} className="rounded-lg bg-ink-50 p-3"><strong>{name.replaceAll("_", " ")}: {dim.score ?? "Unavailable"}</strong><p className="mt-1 text-xs text-ink-600">{dim.explanation}</p></div>)}</div></Card>
      {draft.evidence_review && <Card className="border-amber-200 bg-amber-50 p-4"><p className="text-sm">{draft.evidence_review.message}</p><p className="mt-1 text-sm">Unreviewed source facts: {draft.evidence_review.source_facts_unreviewed} · unresolved conflicts: {draft.evidence_review.unresolved_conflicts}</p></Card>}
      {sections.map((section, si) => <Card key={section.heading} className="space-y-3 p-5"><h2 className="text-lg font-semibold">{section.heading}</h2>{section.items.map((item, ii) => <div key={`${si}-${ii}`}><textarea aria-label={`${section.heading} item ${ii + 1}`} className="min-h-20 w-full rounded-lg border border-ink-200 p-3 text-sm" value={item.text} onChange={(e) => editItem(si, ii, e.target.value)} />{item.evidence?.length > 0 && <details className="mt-1 text-xs text-ink-600"><summary className="cursor-pointer">View source evidence ({item.evidence.length})</summary><ul className="mt-2 space-y-2">{item.evidence.map((source, index) => <li key={`${source.source_type}-${source.source_id}-${source.field}-${index}`} className="rounded bg-ink-50 p-2"><strong>{source.source_type === "source_resume" ? "Resume evidence" : "Candidate profile"} · {source.field}</strong><p className="mt-1 whitespace-pre-wrap">{source.excerpt}</p><p className="mt-1 font-medium">{source.source_review_status === "candidate_confirmed" ? "Candidate-confirmed" : source.source_review_status === "candidate_reviewed" ? "Candidate reviewed; not marked confirmed" : source.source_review_status === "candidate_profile" ? "Profile evidence; not independently confirmed here" : "Unreviewed or not linked to a reviewed fact"}</p>{source.fact_review_statuses?.some((status) => status === "uncertain" || status === "rejected") && <p className="mt-1 text-amber-800">This evidence contains a fact marked uncertain or rejected. Review before use.</p>}</li>)}</ul></details>}</div>)}</Card>)}
      <Card className="space-y-3 p-5"><p className="text-sm text-ink-700">Unsupported claims: {draft.unsupported_claims?.length ?? draft.unsupported_count ?? 0}. Review-required items: {draft.review_claims?.length ?? draft.review_count ?? 0}. Only save claims you can support.</p><Button disabled={busy} onClick={save}>Save new version</Button>{version && <div className="flex flex-wrap items-center gap-3"><span className="text-sm">Version {version.version_number} · {version.approval_status}</span>{version.approval_status !== "approved" && <span className="text-xs text-ink-500">Approve this version before exporting or applying.</span>}{(version.content.review_count > 0 || evidenceReview?.review_status.unresolved_conflicts > 0 || evidenceReview?.source_quality === "sparse_or_unstructured") && <label className="text-sm"><input type="checkbox" checked={confirmReviewed} onChange={(e) => setConfirmReviewed(e.target.checked)} /> I reviewed partially supported statements, acknowledge any unresolved conflicts, and checked the original document where extraction was sparse</label>}<Button disabled={busy || version.approval_status === "approved"} onClick={approve}>Approve this version</Button><Button variant="secondary" disabled={busy || version.approval_status !== "approved"} onClick={() => exportFile("docx")}>Export DOCX</Button><Button variant="secondary" disabled={busy || version.approval_status !== "approved"} onClick={() => exportFile("pdf")}>Export PDF</Button>{(version.job_posting_id || version.external_job_id) && <Button disabled={busy || version.approval_status !== "approved"} onClick={apply}>Apply with approved version</Button>}</div>}</Card></>}
    {resumeId && <Card className="space-y-3 p-5">
      <div><h2 className="text-lg font-semibold">Resume version history</h2><p className="text-xs text-ink-500">Every save creates a new immutable snapshot. Loading a version never overwrites it.</p></div>
      {versionsLoading && <p role="status" className="text-sm text-ink-600">Loading saved versions…</p>}
      {versionsError && <div role="alert" className="space-y-2"><p className="text-sm text-rose-800">{versionsError}</p><Button size="sm" variant="secondary" disabled={versionsLoading} onClick={retryVersions}>Retry version history</Button></div>}
      {!versionsLoading && !versionsError && versions.length === 0 && <p className="text-sm text-ink-600">No saved versions for this source resume yet.</p>}
      {!versionsError && versions.length > 0 && <ul className="space-y-2">{versions.map((saved) => <li key={saved.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-ink-200 p-3"><div><p className="text-sm font-medium">v{saved.version_number} · {saved.variant_name}</p><p className="text-xs text-ink-500">{saved.approval_status} · {saved.created_at ? new Date(saved.created_at).toLocaleString() : "Date unavailable"}</p></div><div className="flex flex-wrap gap-2"><Button size="sm" variant="secondary" onClick={() => loadVersion(saved)}>Load version</Button><Button size="sm" variant="secondary" disabled={Boolean(qualityLoading)} onClick={() => reviewQuality(saved, "pdf")}>{qualityLoading === `${saved.id}:pdf` ? "Checking PDF…" : "Review PDF"}</Button><Button size="sm" variant="secondary" disabled={Boolean(qualityLoading)} onClick={() => reviewQuality(saved, "docx")}>{qualityLoading === `${saved.id}:docx` ? "Checking DOCX…" : "Review DOCX"}</Button></div></li>)}</ul>}
      {qualityReport && <section className="rounded-xl border border-ink-200 bg-ink-50 p-4" aria-live="polite"><h3 className="text-sm font-semibold">Export quality report · {qualityReport.export_format.toUpperCase()} · version {qualityReport.version_number}</h3><p className="mt-2 text-sm">Text coverage: {Math.round((qualityReport.validation?.word_coverage || 0) * 100)}% · Pages: {qualityReport.layout?.page_count ?? "Not available"}</p><p className="mt-1 text-xs text-ink-600">Layout check: {qualityReport.layout?.layout_check || "Not available"} · Rendered pages: {qualityReport.visual_render?.rendered_page_count ?? "Not rendered"}</p><p className="mt-2 text-xs text-ink-600">{qualityReport.disclaimer}</p><p className="mt-1 text-xs font-semibold text-amber-800">Human review required. Open the exported document before using it.</p></section>}
      {draft && versions.length > 0 && <div className="space-y-2 border-t border-ink-200 pt-3"><label className="block text-sm font-medium">Compare current draft with a saved version<select className="mt-1 block w-full rounded-lg border p-2" value={compareVersionId} onChange={(e) => setCompareVersionId(e.target.value)}><option value="">Choose a version</option>{versions.map((saved) => <option key={saved.id} value={saved.id}>v{saved.version_number} · {saved.variant_name}</option>)}</select></label>{comparedVersion && <div className="grid gap-3 md:grid-cols-2"><div className="min-w-0 rounded-lg bg-ink-50 p-3"><h3 className="text-sm font-semibold">Saved v{comparedVersion.version_number}</h3><pre className="mt-2 max-h-72 overflow-auto whitespace-pre-wrap text-xs">{snapshotText(comparedVersion)}</pre></div><div className="min-w-0 rounded-lg bg-ink-50 p-3"><h3 className="text-sm font-semibold">Current draft</h3><pre className="mt-2 max-h-72 overflow-auto whitespace-pre-wrap text-xs">{sections.map((section) => `${section.heading}\n${section.items.map((item) => item.text).join("\n")}`).join("\n\n")}</pre></div></div>}</div>}
    </Card>}
    <p className="text-sm"><Link className="text-brand-700 underline" to="/applications">Track applications</Link></p>
  </main>
}
export default ResumeAILab
