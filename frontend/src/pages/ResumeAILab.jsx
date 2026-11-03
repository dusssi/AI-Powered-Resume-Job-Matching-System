import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import { getMyResumes, getResumeReview, getResumeVersions, saveResumeVersion, getResumeDraftPreview, checkResumeDraftClaims, downloadResumeVersion, getResumeExportQuality } from "../services/api"

function ResumeAILab() {
  const [resumes, setResumes] = useState([])
  const [selectedId, setSelectedId] = useState("")
  const [review, setReview] = useState(null)
  const [versions, setVersions] = useState([])
  const [structuredPreview, setStructuredPreview] = useState(null)
  const [claimReport, setClaimReport] = useState(null)
  const [checkingClaims, setCheckingClaims] = useState(false)
  const [draftText, setDraftText] = useState("")
  const [variantName, setVariantName] = useState("General")
  const [loading, setLoading] = useState(true)
  const [reviewLoading, setReviewLoading] = useState(false)
  const [versionsLoading, setVersionsLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")
  const [exporting, setExporting] = useState("")
  const [qualityReport, setQualityReport] = useState(null)
  const [qualityLoading, setQualityLoading] = useState("")

  useEffect(() => {
    let active = true
    getMyResumes()
      .then((data) => {
        if (!active) return
        const items = data.resumes || []
        setResumes(items)
        if (items.length) setSelectedId(String(items[0].resume_id))
      })
      .catch((err) => { if (active) setError(err.message || "Could not load your resumes.") })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  useEffect(() => {
    if (!selectedId) {
      setReview(null)
      setVersions([])
      setStructuredPreview(null)
      setClaimReport(null)
      setDraftText("")
      return undefined
    }
    let active = true
    setReviewLoading(true)
    setVersionsLoading(true)
    setError("")
    setNotice("")
    setReview(null)
    setVersions([])
    setStructuredPreview(null)
    setClaimReport(null)
    getResumeDraftPreview(selectedId)
      .then((data) => { if (active) setStructuredPreview(data) })
      .catch((err) => { if (active) setError(err.message || "Could not structure source text.") })
    getResumeReview(selectedId)
      .then((data) => {
        if (!active) return
        setReview(data)
        setDraftText(data.extracted_text || "")
      })
      .catch((err) => { if (active) setError(err.message || "Could not load this resume.") })
      .finally(() => { if (active) setReviewLoading(false) })
    getResumeVersions(selectedId)
      .then((data) => { if (active) setVersions(data || []) })
      .catch((err) => { if (active) setError(err.message || "Could not load saved versions.") })
      .finally(() => { if (active) setVersionsLoading(false) })
    return () => { active = false }
  }, [selectedId])

  async function handleClaimCheck() {
    if (!selectedId || !draftText.trim()) return
    setCheckingClaims(true)
    setError("")
    try {
      const report = await checkResumeDraftClaims(selectedId, draftText)
      setClaimReport(report)
    } catch (err) {
      setError(err.message || "Could not review draft claims.")
    } finally {
      setCheckingClaims(false)
    }
  }

  async function handleSaveVersion() {
    if (!selectedId || !draftText.trim()) return
    setSaving(true)
    setError("")
    setNotice("")
    try {
      const saved = await saveResumeVersion(selectedId, {
        variant_name: variantName,
        content: { resume_text: draftText },
      })
      setVersions((current) => [saved, ...current.filter((item) => item.id !== saved.id)])
      setNotice(`Version ${saved.version_number} saved. Your uploaded source remains unchanged.`)
    } catch (err) {
      setError(err.message || "Could not save this version.")
    } finally {
      setSaving(false)
    }
  }


  async function handleQualityReview(version, format) {
    const key = `${version.id}:${format}`
    setQualityLoading(key)
    setQualityReport(null)
    setError("")
    try {
      const result = await getResumeExportQuality(version.id, format)
      setQualityReport(result)
    } catch (err) {
      setError(err.message || "Could not inspect this export.")
    } finally {
      setQualityLoading("")
    }
  }

  async function handleExport(version, format) {
    const key = `${version.id}:${format}`
    setExporting(key)
    setError("")
    try {
      await downloadResumeVersion(version.id, format)
      setNotice(`${format.toUpperCase()} export prepared for version ${version.version_number}.`)
    } catch (err) {
      setError(err.message || "Could not export this version.")
    } finally {
      setExporting("")
    }
  }

  function loadVersion(version) {
    setDraftText(version.content?.resume_text || "")
    setVariantName(version.variant_name)
    setNotice(`Loaded version ${version.version_number} into the editor. Saving changes will create a new version.`)
  }

  return (
    <main className="min-h-[calc(100vh-64px)] bg-canvas px-4 py-8 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-6xl">
        <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-brand-700">CareerMatch AI · Resume workspace</p>
            <h1 className="mt-2 text-3xl font-bold tracking-tight text-ink-950 sm:text-4xl">Resume AI Lab</h1>
            <p className="mt-2 max-w-2xl text-ink-600">Review your extracted source, make deliberate edits and save independent resume versions. No AI-generated facts are added.</p>
          </div>
          <Link to="/upload-resume" className="inline-flex min-h-11 items-center rounded-full bg-brand-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-brand-800">Upload another resume</Link>
        </div>

        <section className="rounded-2xl border border-ink-200 bg-white p-5 shadow-sm sm:p-7">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h2 className="text-lg font-semibold text-ink-950">Choose a source resume</h2>
              <p className="mt-1 text-sm text-ink-600">Only resumes belonging to your signed-in account are available.</p>
            </div>
            <label className="text-sm font-medium text-ink-700">
              Resume
              <select value={selectedId} onChange={(event) => setSelectedId(event.target.value)} disabled={loading || resumes.length === 0} className="mt-1 block min-w-64 rounded-xl border border-ink-200 bg-white px-3 py-2.5 text-sm">
                {resumes.length === 0 && <option value="">No resumes uploaded</option>}
                {resumes.map((item) => <option key={item.resume_id} value={String(item.resume_id)}>{item.filename}</option>)}
              </select>
            </label>
          </div>

          {loading && <p role="status" className="mt-8 text-sm text-ink-600">Loading your resume library…</p>}
          {error && <div role="alert" className="mt-6 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}</div>}
          {notice && <div role="status" className="mt-6 rounded-xl border border-brand-200 bg-brand-50 p-4 text-sm text-brand-900">{notice}</div>}
          {!loading && !error && resumes.length === 0 && <div className="mt-8 rounded-xl border border-dashed border-ink-300 bg-canvas p-8 text-center"><h3 className="font-semibold text-ink-950">Your library is empty</h3><p className="mt-2 text-sm text-ink-600">Upload a PDF resume to begin source review.</p></div>}
          {reviewLoading && <p role="status" className="mt-8 text-sm text-ink-600">Loading extracted source…</p>}

          {review && !reviewLoading && (
            <div className="mt-8 space-y-7">
              <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(260px,0.65fr)]">
                <section className="min-w-0">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-base font-semibold text-ink-950">Original extracted source</h3>
                    <span className="rounded-full bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-800">Read only</span>
                  </div>
                  <pre className="mt-3 max-h-[420px] overflow-auto whitespace-pre-wrap break-words rounded-xl border border-ink-200 bg-canvas p-4 text-sm leading-6 text-ink-800">{review.extracted_text}</pre>
                </section>
                <aside className="space-y-5">
                  <section className="rounded-xl border border-ink-200 p-4">
                    <h3 className="font-semibold text-ink-950">Detected skills</h3>
                    <p className="mt-1 text-xs text-ink-500">Parser outputs, not independently verified claims.</p>
                    <div className="mt-3 flex flex-wrap gap-2">
                      {(review.skills || []).length ? review.skills.map((skill) => <span key={skill} className="rounded-full border border-ink-200 bg-white px-3 py-1.5 text-sm text-ink-800">{skill}</span>) : <p className="text-sm text-ink-600">No skills were detected.</p>}
                    </div>
                  </section>
                  <section className="rounded-xl border border-amber-200 bg-amber-50 p-4">
                    <h3 className="font-semibold text-amber-950">Factuality check</h3>
                    <ul className="mt-2 list-disc space-y-2 pl-5 text-sm leading-5 text-amber-900">
                      <li>Verify names, dates, education and employment details.</li>
                      <li>Confirm every skill reflects your actual experience.</li>
                      <li>Never add achievements or metrics that you cannot support.</li>
                    </ul>
                  </section>
                </aside>
              </div>

              {structuredPreview && (
                <section className="rounded-2xl border border-ink-200 p-4 sm:p-6">
                  <h3 className="text-lg font-semibold text-ink-950">Source-grounded structure preview</h3>
                  <p className="mt-1 text-sm text-ink-600">Existing text grouped under recognized headings. Nothing is rewritten or added.</p>
                  <div className="mt-4 grid gap-3 sm:grid-cols-2">
                    {Object.entries(structuredPreview.sections || {}).map(([heading, sectionText]) => (
                      <article key={heading} className="rounded-xl border border-ink-200 bg-canvas p-4">
                        <h4 className="font-semibold text-ink-900">{heading}</h4>
                        <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-ink-700">{sectionText}</p>
                      </article>
                    ))}
                  </div>
                </section>
              )}

              <section className="rounded-2xl border border-ink-200 p-4 sm:p-6">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h3 className="text-lg font-semibold text-ink-950">Draft editor</h3>
                    <p className="mt-1 text-sm text-ink-600">The editor starts with extracted text. Edit it yourself; saving creates a new snapshot.</p>
                  </div>
                  <span className="rounded-full bg-canvas px-3 py-1 text-xs font-semibold text-ink-600">Manual editing</span>
                </div>
                <div className="mt-4 grid gap-4 sm:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
                  <label className="text-sm font-medium text-ink-700">Variant name
                    <input value={variantName} onChange={(event) => setVariantName(event.target.value)} maxLength={80} className="mt-1 block w-full rounded-xl border border-ink-200 px-3 py-2.5" placeholder="e.g. Backend Developer" />
                  </label>
                  <div className="text-xs leading-5 text-ink-500 sm:self-end">Save is explicit. Existing versions are never overwritten; each save creates the next version number.</div>
                </div>
                <label className="mt-4 block text-sm font-medium text-ink-700">Resume text
                  <textarea value={draftText} onChange={(event) => setDraftText(event.target.value)} rows={16} maxLength={20000} className="mt-1 block w-full rounded-xl border border-ink-200 bg-white p-3 font-mono text-sm leading-6 text-ink-800" />
                </label>
                <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
                  <p className="text-xs text-ink-500">{draftText.length.toLocaleString()} / 20,000 characters</p>
                  <div className="flex flex-wrap gap-2">
                    <button type="button" onClick={handleClaimCheck} disabled={checkingClaims || !draftText.trim()} className="inline-flex min-h-11 items-center rounded-full border border-ink-300 px-5 py-2.5 text-sm font-semibold text-ink-800 hover:bg-canvas disabled:opacity-50">{checkingClaims ? "Checking…" : "Review factual support"}</button>
                  <button type="button" onClick={handleSaveVersion} disabled={saving || !draftText.trim() || !variantName.trim()} className="inline-flex min-h-11 items-center rounded-full bg-brand-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-brand-800 disabled:cursor-not-allowed disabled:opacity-50">{saving ? "Saving…" : "Save new version"}</button>
                  </div>
                </div>
                {claimReport && (
                  <section className="mt-5 rounded-xl border border-amber-200 bg-amber-50 p-4">
                    <h4 className="font-semibold text-amber-950">Source comparison — review required</h4>
                    <p className="mt-1 text-sm text-amber-900">{claimReport.disclaimer}</p>
                    <div className="mt-3 flex flex-wrap gap-3 text-xs font-semibold text-amber-950"><span>{claimReport.unsupported_count} unsupported</span><span>{claimReport.review_count} need review</span></div>
                    <ul className="mt-3 space-y-2">
                      {(claimReport.statements || []).map((item, index) => (
                        <li key={index} className="rounded-lg border border-amber-200 bg-white/70 p-3">
                          <div className="flex flex-wrap items-center justify-between gap-2"><span className="text-xs font-bold uppercase tracking-wide">{item.status.replace("_", " ")}</span><span className="text-xs">Overlap: {Math.round(item.source_token_overlap * 100)}%</span></div>
                          <p className="mt-1 text-sm text-amber-950">{item.text}</p>
                          <p className="mt-1 text-xs text-amber-800">{item.message}</p>
                        </li>
                      ))}
                    </ul>
                    <p className="mt-3 text-xs text-amber-900">Text overlap is not proof of truth. Manually verify every claim before using this resume.</p>
                  </section>
                )}
              </section>

              {qualityReport && (
                <section className="rounded-2xl border border-ink-200 bg-canvas p-4 sm:p-6" aria-live="polite">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <h3 className="text-lg font-semibold text-ink-950">Export quality report</h3>
                      <p className="mt-1 text-sm text-ink-600">Version {qualityReport.version_number} · {qualityReport.variant_name} · {qualityReport.export_format.toUpperCase()}</p>
                    </div>
                    <span className="rounded-full border border-amber-300 bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-900">Human review required</span>
                  </div>
                  <div className="mt-4 grid gap-3 sm:grid-cols-3">
                    <div className="rounded-xl border border-ink-200 bg-white p-3"><p className="text-xs text-ink-500">Text coverage</p><p className="mt-1 text-xl font-bold text-ink-950">{Math.round((qualityReport.report?.word_coverage || 0) * 100)}%</p></div>
                    <div className="rounded-xl border border-ink-200 bg-white p-3"><p className="text-xs text-ink-500">Pages rendered</p><p className="mt-1 text-xl font-bold text-ink-950">{qualityReport.report?.visual_render?.page_count ?? "Unavailable"}</p></div>
                    <div className="rounded-xl border border-ink-200 bg-white p-3"><p className="text-xs text-ink-500">Missing word occurrences</p><p className="mt-1 text-xl font-bold text-ink-950">{qualityReport.report?.missing_token_count ?? "—"}</p></div>
                  </div>
                  <p className="mt-3 text-sm leading-6 text-ink-700">{qualityReport.disclaimer}</p>
                  {qualityReport.report?.visual_render?.pages?.length > 0 && (
                    <ul className="mt-3 grid gap-2 sm:grid-cols-2">
                      {qualityReport.report.visual_render.pages.map((page) => (
                        <li key={page.page} className="rounded-lg border border-ink-200 bg-white p-3 text-xs text-ink-700">
                          <span className="font-semibold">Page {page.page}</span>
                          <span className="ml-2">{page.render_width_px} × {page.render_height_px}px</span>
                          <span className="ml-2">Content occupancy: {Math.round(page.nonwhite_pixel_ratio * 100)}%</span>
                        </li>
                      ))}
                    </ul>
                  )}
                  {qualityReport.report?.visual_render?.rendered === false && <p className="mt-3 text-sm text-amber-800">{qualityReport.report.visual_render.reason}</p>}
                </section>
              )}

              <section>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div><h3 className="text-lg font-semibold text-ink-950">Version history</h3><p className="mt-1 text-sm text-ink-600">Private snapshots linked to this source resume.</p></div>
                  <span className="rounded-full border border-ink-200 px-3 py-1 text-xs font-medium text-ink-600">{versions.length} saved</span>
                </div>
                {versionsLoading ? <p role="status" className="mt-4 text-sm text-ink-600">Loading version history…</p> : versions.length === 0 ? <p className="mt-4 rounded-xl border border-dashed border-ink-300 p-5 text-sm text-ink-600">No saved versions yet. Your first save will appear here.</p> : (
                  <ol className="mt-4 grid gap-3 sm:grid-cols-2">
                    {versions.map((version) => (
                      <li key={version.id} className="rounded-xl border border-ink-200 bg-white p-4">
                        <div className="flex items-center justify-between gap-2"><span className="font-semibold text-ink-950">Version {version.version_number}</span><span className="text-xs text-ink-500">{new Date(version.created_at).toLocaleString()}</span></div>
                        <p className="mt-1 text-sm text-ink-700">{version.variant_name}</p>
                        <div className="mt-3 flex flex-wrap gap-2">
                          <button type="button" onClick={() => loadVersion(version)} className="rounded-full border border-ink-200 px-4 py-2 text-sm font-semibold text-ink-800 hover:bg-canvas">Load into editor</button>
                          <button type="button" onClick={() => handleQualityReview(version, "pdf")} disabled={Boolean(qualityLoading)} className="rounded-full border border-ink-300 px-4 py-2 text-sm font-semibold text-ink-800 hover:bg-canvas disabled:opacity-50">{qualityLoading === `${version.id}:pdf` ? "Checking…" : "Review PDF quality"}</button>
                          <button type="button" onClick={() => handleQualityReview(version, "docx")} disabled={Boolean(qualityLoading)} className="rounded-full border border-ink-300 px-4 py-2 text-sm font-semibold text-ink-800 hover:bg-canvas disabled:opacity-50">{qualityLoading === `${version.id}:docx` ? "Checking…" : "Review DOCX quality"}</button>
                          <button type="button" onClick={() => handleExport(version, "pdf")} disabled={Boolean(exporting)} className="rounded-full border border-brand-300 px-4 py-2 text-sm font-semibold text-brand-800 hover:bg-brand-50 disabled:opacity-50">{exporting === `${version.id}:pdf` ? "Preparing…" : "Export PDF"}</button>
                          <button type="button" onClick={() => handleExport(version, "docx")} disabled={Boolean(exporting)} className="rounded-full border border-brand-300 px-4 py-2 text-sm font-semibold text-brand-800 hover:bg-brand-50 disabled:opacity-50">{exporting === `${version.id}:docx` ? "Preparing…" : "Export DOCX"}</button>
                        </div>
                      </li>
                    ))}
                  </ol>
                )}
              </section>
              <p className="text-xs leading-5 text-ink-500">Saved versions are snapshots of the text you submit. The source comparison is a heuristic review aid, not factual verification. Exports are generated only from explicitly saved versions; original uploaded files remain unchanged. PDF and DOCX contain selectable text.</p>
            </div>
          )}
        </section>
      </div>
    </main>
  )
}

export default ResumeAILab
