import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import {
  approveResumeVersion,
  downloadResumeVersion,
  getMyResumes,
  getResumeReview,
  listResumeVersions,
  deleteResumeVersion,
  previewResumeDraft,
  previewResumePdf,
  restoreResumeVersion,
  saveResumeVersion,
  updateResumeVersion,
} from "../services/api"
import JdAnalysisPanel from "../components/resume/JdAnalysisPanel"
import "./ResumeAILab.css"

const TEMPLATE_ID = "classic_professional"

const INPUT_MODES = [
  { id: "source_resume", label: "Source resume lines", hint: "Reorder exact lines from the uploaded resume for a pasted or matched job." },
  { id: "profile", label: "Profile records", hint: "Build the draft from the education, experience and skills saved in your profile." },
  { id: "target_role", label: "Target role or domain", hint: "Profile records tailored to a target role; the target is saved with the version." },
]

function ResumeDocumentPreview({ preview, loading, error, onRefresh }) {
  return (
    <section className="resume-document-preview" aria-labelledby="resume-document-preview-title">
      <div className="resume-preview-toolbar">
        <div>
          <h3 id="resume-document-preview-title" className="font-semibold text-ink-950">A4 resume preview</h3>
          <p className="text-sm text-ink-600">Rendered on the server as one A4 page. This is byte-for-byte the file you download.</p>
        </div>
        <div className="resume-preview-controls" role="group" aria-label="Resume preview controls">
          <button type="button" onClick={onRefresh} disabled={loading} aria-label="Refresh preview">
            {loading ? "Rendering..." : "Refresh preview"}
          </button>
          {preview?.url && (
            <a className="resume-preview-download" href={preview.url} download="resume-preview.pdf">
              Download preview PDF
            </a>
          )}
        </div>
      </div>
      {error && (
        <p role="alert" className="mt-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
          {error}
        </p>
      )}
      {!preview && !error && (
        <p role="status" className="mt-3 text-sm text-ink-600">
          The server renders the draft when you preview it; no page is laid out in the browser.
        </p>
      )}
      {preview?.url && (
        <>
          <p className="resume-preview-meta" data-testid="resume-pdf-meta">
            Page {preview.pages} of {preview.pages}
            {preview.sha256 ? ` · SHA-256 ${preview.sha256.slice(0, 12)}…` : ""}
          </p>
          <iframe
            className="resume-pdf-frame"
            title="A4 resume PDF preview"
            src={preview.url}
          />
          {preview.adjustments.length > 0 && (
            <div role="status" className="resume-preview-adjustments">
              <strong>Fit adjustments applied to keep one page</strong>
              <ul>
                {preview.adjustments.map((adjustment, index) => (
                  <li key={`${adjustment.section}-${adjustment.index}-${index}`}>
                    {adjustment.section}: {adjustment.reason === "omitted_low_relevance"
                      ? "a low-priority item was omitted"
                      : adjustment.reason === "summary_trimmed_to_line_limit"
                        ? "the summary was capped at three lines"
                        : "the item was condensed"}
                  </li>
                ))}
              </ul>
              <p>Your full content stays in the saved version. Review and approve these adjustments before exporting.</p>
            </div>
          )}
        </>
      )}
    </section>
  )
}

function ResumeAILab() {
  const [resumes, setResumes] = useState([])
  const [selectedId, setSelectedId] = useState("")
  const [review, setReview] = useState(null)
  const [loading, setLoading] = useState(true)
  const [libraryError, setLibraryError] = useState("")
  const [reviewError, setReviewError] = useState(null)
  const [jobDescription, setJobDescription] = useState("")
  const [inputMode, setInputMode] = useState("source_resume")
  const [targetRole, setTargetRole] = useState("")
  const [targetDomain, setTargetDomain] = useState("")
  const [editingVersionId, setEditingVersionId] = useState(null)
  const [variantName, setVariantName] = useState("Tailored draft")
  const [preview, setPreview] = useState(null)
  const [pdfPreview, setPdfPreview] = useState(null)
  const [pdfLoading, setPdfLoading] = useState(false)
  const [pdfError, setPdfError] = useState("")
  const [sections, setSections] = useState([])
  const [versions, setVersions] = useState([])
  const [tailorLoading, setTailorLoading] = useState(false)
  const [versionLoading, setVersionLoading] = useState(false)
  const [tailorError, setTailorError] = useState("")
  const [restoringVersionId, setRestoringVersionId] = useState(null)

  useEffect(() => {
    let active = true
    getMyResumes()
      .then((data) => {
        if (!active) return
        const items = data.resumes || []
        setResumes(items)
        if (items.length) setSelectedId(String(items[0].resume_id))
      })
      .catch((err) => {
        if (active) setLibraryError(err.message || "Could not load your resumes.")
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => { active = false }
  }, [])

  useEffect(() => {
    if (!selectedId) return undefined
    let active = true
    getResumeReview(selectedId)
      .then((data) => {
        if (active) {
          setReview(data)
          setReviewError(null)
        }
      })
      .catch((err) => {
        if (active) {
          setReviewError({
            resumeId: selectedId,
            message: err.message || "Could not load this resume.",
          })
        }
      })
    return () => { active = false }
  }, [selectedId])

  useEffect(() => {
    if (!selectedId) return undefined
    let active = true
    listResumeVersions(selectedId)
      .then((items) => { if (active) setVersions(items) })
      .catch((err) => { if (active) setTailorError(err.message || "Could not load saved versions.") })
    return () => { active = false }
  }, [selectedId])

  useEffect(() => () => {
    if (pdfPreview?.url) URL.revokeObjectURL(pdfPreview.url)
  }, [pdfPreview])

  async function loadServerPdf() {
    if (!selectedId) return
    setPdfLoading(true)
    setPdfError("")
    try {
      const result = await previewResumePdf({
        sourceResumeId: selectedId,
        jobDescription,
        inputMode,
        targetRole,
        targetDomain,
      })
      const url = URL.createObjectURL(result.blob)
      setPdfPreview({ ...result, url })
    } catch (err) {
      setPdfError(err.message || "Could not render the resume PDF.")
    } finally {
      setPdfLoading(false)
    }
  }

  async function handlePreview(event) {
    event.preventDefault()
    setTailorError("")
    setPreview(null)
    setTailorLoading(true)
    try {
      const result = await previewResumeDraft({
        sourceResumeId: selectedId,
        jobDescription,
        inputMode,
        targetRole,
        targetDomain,
      })
      setPreview(result)
      setSections(result.sections || [])
      setPdfPreview(null)
      setPdfError("")
    } catch (err) {
      setTailorError(err.message || "Could not create a source-grounded draft.")
    } finally {
      setTailorLoading(false)
      await loadServerPdf()
    }
  }

  async function handleSaveVersion() {
    setTailorError("")
    setVersionLoading(true)
    try {
      const payloadSections = sections.map((section) => ({
        heading: section.heading,
        items: section.items.map((item) => ({ text: item.text })),
      }))
      if (editingVersionId) {
        await updateResumeVersion(editingVersionId, {
          sections: payloadSections,
          variantName,
        })
        setEditingVersionId(null)
      } else {
        await saveResumeVersion({
          sourceResumeId: selectedId,
          jobDescription,
          inputMode,
          targetRole,
          targetDomain,
          variantName,
          templateId: TEMPLATE_ID,
          sections: payloadSections,
        })
      }
      setVersions(await listResumeVersions(selectedId))
    } catch (err) {
      setTailorError(err.message || "Could not save this version.")
    } finally {
      setVersionLoading(false)
    }
  }

  async function handleApprove(versionId) {
    setTailorError("")
    try {
      await approveResumeVersion(versionId, true)
      setVersions(await listResumeVersions(selectedId))
    } catch (err) {
      setTailorError(err.message || "Could not approve this version.")
    }
  }

  async function handleDelete(versionId) {
    setTailorError("")
    try {
      await deleteResumeVersion(versionId)
      if (editingVersionId === versionId) setEditingVersionId(null)
      setVersions(await listResumeVersions(selectedId))
    } catch (err) {
      setTailorError(err.message || "Could not delete this draft.")
    }
  }

  function handleEdit(version) {
    setEditingVersionId(version.id)
    setVariantName(version.variant_name)
    setSections(
      (version.content?.sections || []).map((section) => ({
        heading: section.heading,
        items: (section.items || []).map((item) => ({
          text: item.text,
          support_status: item.support_status,
          evidence: item.evidence || [],
        })),
      })),
    )
    setTailorError("")
  }

  async function handleExport(versionId, format) {
    setTailorError("")
    try {
      await downloadResumeVersion(versionId, format)
    } catch (err) {
      setTailorError(err.message || "Could not export this version.")
    }
  }

  async function handleRestore(versionId) {
    setTailorError("")
    setRestoringVersionId(versionId)
    try {
      await restoreResumeVersion(versionId)
      setVersions(await listResumeVersions(selectedId))
    } catch (err) {
      setTailorError(err.message || "Could not restore this version.")
    } finally {
      setRestoringVersionId(null)
    }
  }

  function updateDraftItem(sectionIndex, itemIndex, value) {
    setSections((current) => current.map((section, index) => (
      index !== sectionIndex
        ? section
        : {
            ...section,
            items: section.items.map((item, row) => (
              row === itemIndex ? { ...item, text: value } : item
            )),
          }
    )))
  }

  function isSourceBacked(value) {
    const normalized = value.trim().replace(/\s+/g, " ").toLowerCase()
    return Boolean(normalized && review?.extracted_text?.replace(/\s+/g, " ").toLowerCase().includes(normalized))
  }

  const currentReviewError = reviewError?.resumeId === selectedId
    ? reviewError.message
    : ""
  const isReviewLoading = Boolean(selectedId)
    && !currentReviewError
    && String(review?.resume_id) !== selectedId

  return (
    <main className="min-h-[calc(100vh-64px)] bg-canvas px-4 py-8 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-6xl">
        <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-brand-700">CareerMatch AI · Resume workspace</p>
            <h1 className="mt-2 text-3xl font-bold tracking-tight text-ink-950 sm:text-4xl">Resume AI Lab</h1>
            <p className="mt-2 max-w-2xl text-ink-600">Review the original source, create an editable source-grounded draft, and approve a named version before export.</p>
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
              {/* A native select sizes itself to its longest option, so it must be
                  told to shrink on narrow screens or a long resume filename
                  pushes the page into horizontal overflow. */}
              <select value={selectedId} onChange={(event) => setSelectedId(event.target.value)} disabled={loading || resumes.length === 0} className="mt-1 block w-full min-w-0 max-w-full rounded-xl border border-ink-200 bg-white px-3 py-2.5 text-sm sm:w-auto sm:min-w-64">
                {resumes.length === 0 && <option value="">No resumes uploaded</option>}
                {resumes.map((item) => <option key={item.resume_id} value={String(item.resume_id)}>{item.filename}</option>)}
              </select>
            </label>
          </div>

          {loading && <p role="status" className="mt-8 text-sm text-ink-600">Loading your resume library…</p>}
          {libraryError && <div role="alert" className="mt-6 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{libraryError}</div>}
          {!loading && !libraryError && resumes.length === 0 && <div className="mt-8 rounded-xl border border-dashed border-ink-300 bg-canvas p-8 text-center"><h3 className="font-semibold text-ink-950">Your library is empty</h3><p className="mt-2 text-sm text-ink-600">Upload a PDF or DOCX resume to begin source review.</p></div>}

          {currentReviewError && <div role="alert" className="mt-6 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{currentReviewError}</div>}
          {isReviewLoading && <p role="status" className="mt-8 text-sm text-ink-600">Loading extracted source…</p>}
          {review && String(review.resume_id) === selectedId && (
            <div className="mt-8 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(280px,0.7fr)]">
              <section className="min-w-0">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-base font-semibold text-ink-950">Extracted source text</h3>
                  <span className="rounded-full bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-800">Original source · read only</span>
                </div>
                <pre className="mt-3 max-h-[620px] overflow-auto whitespace-pre-wrap break-words rounded-xl border border-ink-200 bg-canvas p-4 text-sm leading-6 text-ink-800">{review.extracted_text}</pre>
              </section>
              <aside className="space-y-5">
                <section className="rounded-xl border border-ink-200 p-4">
                  <h3 className="font-semibold text-ink-950">Detected skills</h3>
                  <p className="mt-1 text-xs text-ink-500">Parser outputs are not independently verified claims.</p>
                  <div className="mt-3 flex flex-wrap gap-2">
                    {(review.skills || []).length ? review.skills.map((skill) => <span key={skill} className="rounded-full border border-ink-200 bg-white px-3 py-1.5 text-sm text-ink-800">{skill}</span>) : <p className="text-sm text-ink-600">No skills were detected.</p>}
                  </div>
                </section>
                <section className="rounded-xl border border-amber-200 bg-amber-50 p-4">
                  <h3 className="font-semibold text-amber-950">Before tailoring</h3>
                  <ul className="mt-2 list-disc space-y-2 pl-5 text-sm leading-5 text-amber-900">
                    <li>Check names, dates, education and employment details against your original document.</li>
                    <li>Confirm that each detected skill genuinely reflects your experience.</li>
                    <li>Do not treat parser output as proof of proficiency.</li>
                  </ul>
                </section>
                <p className="text-xs leading-5 text-ink-500">Source evidence is not factual verification. Verify every statement against your original document.</p>
              </aside>
            </div>
          )}

          {!loading && !libraryError && resumes.length > 0 && (
            <section className="mt-8 border-t border-ink-200 pt-7">
              <h2 className="text-xl font-semibold text-ink-950">Tailor using source evidence</h2>
              <p className="mt-1 text-sm text-ink-600">Paste a job description. The draft reorders exact source lines; it does not generate new candidate claims.</p>
              <form onSubmit={handlePreview} className="mt-4 space-y-4">
                <div className="block max-w-md text-sm font-medium text-ink-700">
                  <label htmlFor="resume-input-mode">Draft source</label>
                  <select id="resume-input-mode" value={inputMode} onChange={(event) => { setInputMode(event.target.value); setEditingVersionId(null) }} className="mt-1 block w-full rounded-xl border border-ink-200 bg-white px-3 py-2.5">
                    {INPUT_MODES.map((mode) => <option key={mode.id} value={mode.id}>{mode.label}</option>)}
                  </select>
                  <p className="mt-1 text-xs font-normal text-ink-500">
                    {INPUT_MODES.find((mode) => mode.id === inputMode)?.hint}
                  </p>
                </div>
                {inputMode === "target_role" && (
                  <div className="grid gap-3 sm:grid-cols-2">
                    <label className="block text-sm font-medium text-ink-700">
                      Target role
                      <input value={targetRole} onChange={(event) => setTargetRole(event.target.value)} maxLength={80} className="mt-1 block w-full rounded-xl border border-ink-200 px-3 py-2.5" placeholder="Data Platform Engineer" />
                    </label>
                    <label className="block text-sm font-medium text-ink-700">
                      Target domain (optional)
                      <input value={targetDomain} onChange={(event) => setTargetDomain(event.target.value)} maxLength={80} className="mt-1 block w-full rounded-xl border border-ink-200 px-3 py-2.5" placeholder="Fintech" />
                    </label>
                  </div>
                )}
                <label className="block text-sm font-medium text-ink-700">
                  Job description {inputMode === "source_resume" ? "" : "(optional)"}
                  <textarea value={jobDescription} onChange={(event) => setJobDescription(event.target.value)} maxLength={20000} rows={6} className="mt-1 block w-full rounded-xl border border-ink-200 px-3 py-2.5" placeholder={inputMode === "source_resume" ? "Paste at least 30 characters from the target job..." : "Optional: paste a job description to tailor the wording."} />
                </label>
                <button type="submit" disabled={!selectedId || tailorLoading || (inputMode === "source_resume" && jobDescription.trim().length < 30) || (inputMode === "target_role" && !targetRole.trim() && !targetDomain.trim())} className="min-h-11 rounded-xl bg-brand-700 px-5 py-2.5 text-sm font-semibold text-white disabled:opacity-50">{tailorLoading ? "Preparing draft..." : "Preview draft"}</button>
              </form>
              <JdAnalysisPanel sourceResumeId={selectedId} jobDescription={jobDescription} />

              {tailorError && <p role="alert" className="mt-4 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{tailorError}</p>}
              {tailorLoading && <p role="status" className="mt-4 text-sm text-ink-600">Selecting source sections...</p>}

              {(preview || editingVersionId) && (
                <div className="mt-6 space-y-5">
                  {preview?.factual_warning && (
                    <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
                      <strong>Factual warning:</strong> {preview.factual_warning}
                    </div>
                  )}
                  {preview?.dedup_report?.length > 0 && (
                    <div role="status" className="rounded-xl border border-ink-200 bg-canvas p-4 text-xs text-ink-700">
                      <strong className="text-ink-900">Duplicate lines collapsed ({preview.dedup_report.length}):</strong>
                      <ul className="mt-1 list-disc space-y-0.5 pl-5">
                        {preview.dedup_report.map((entry, index) => (
                          <li key={index}>{entry.text} <span className="text-ink-500">(kept in {entry.kept_in})</span></li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {preview?.summary && (
                    <p className="text-sm text-ink-600">
                      Professional summary: {preview.summary.status === "grounded"
                        ? `generated deterministically (not AI) — ${preview.summary.text}`
                        : "needs more profile information before export."}
                    </p>
                  )}
                  {preview?.needs_input?.length > 0 && (
                    <ul role="alert" className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
                      {preview.needs_input.map((entry) => <li key={entry.section}>{entry.section}: {entry.reason}</li>)}
                    </ul>
                  )}
                  {preview?.analysis && <p className="text-sm text-ink-600">Source text comparison score: {preview.analysis.overall_score ?? "not available"} / 100. This is not a hiring prediction.</p>}
                  <label className="block max-w-md text-sm font-medium text-ink-700">
                    Saved version name
                    <input value={variantName} onChange={(event) => setVariantName(event.target.value)} maxLength={80} className="mt-1 block w-full rounded-xl border border-ink-200 px-3 py-2.5" />
                  </label>
                  <p className="text-sm text-ink-600">
                    Template: <strong>Reference A4</strong> · single column, one page, embedded Caladea.
                    Every export uses this template so the preview and the download match exactly.
                  </p>
                  <ResumeDocumentPreview
                    preview={pdfPreview}
                    loading={pdfLoading}
                    error={pdfError}
                    onRefresh={loadServerPdf}
                  />
                  <div className="grid gap-5 lg:grid-cols-2">
                    <section>
                      <h3 className="font-semibold text-ink-950">Original source · read only</h3>
                      <pre className="mt-2 max-h-[520px] overflow-auto whitespace-pre-wrap rounded-xl border border-ink-200 bg-canvas p-4 text-sm leading-6">{review?.extracted_text}</pre>
                    </section>
                    <section>
                      <h3 className="font-semibold text-ink-950">Proposed draft · editable</h3>
                      <div className="mt-2 space-y-4">
                        {sections.map((section, sectionIndex) => (
                          <fieldset key={`${section.heading}-${sectionIndex}`} className="rounded-xl border border-ink-200 p-4">
                            <legend className="px-1 font-semibold text-ink-900">{section.heading}</legend>
                            <div className="space-y-3">
                              {section.items.map((item, itemIndex) => (
                                <div key={`${section.heading}-${itemIndex}`}>
                                  <textarea aria-label={`${section.heading} draft item ${itemIndex + 1}`} value={item.text} onChange={(event) => updateDraftItem(sectionIndex, itemIndex, event.target.value)} rows={Math.min(6, Math.max(2, item.text.split("\n").length))} className="w-full rounded-lg border border-ink-200 px-3 py-2 text-sm" />
                                  <p className={`mt-1 text-xs ${isSourceBacked(item.text) ? "text-emerald-700" : "text-amber-800"}`}>{isSourceBacked(item.text) ? "Source excerpt matched; candidate verification still required." : "Factual warning: this edit no longer exactly matches the source excerpt."}</p>
                                  {item.priority && (
                                    <p className="mt-1 text-[11px] leading-4 text-ink-600">
                                      <span className={`font-semibold uppercase tracking-wide ${item.priority === "high" ? "text-brand-800" : "text-ink-500"}`}>{item.priority} priority</span>
                                      {item.why ? ` — ${item.why}` : ""}
                                    </p>
                                  )}
                                </div>
                              ))}
                            </div>
                          </fieldset>
                        ))}
                      </div>
                    </section>
                  </div>
                  <button type="button" onClick={handleSaveVersion} disabled={versionLoading} className="min-h-11 rounded-xl bg-brand-700 px-5 py-2.5 text-sm font-semibold text-white disabled:opacity-50">{versionLoading ? "Saving..." : editingVersionId ? "Update draft" : "Save named version"}</button>
                </div>
              )}

              {editingVersionId && (
                <p className="mt-6 rounded-xl border border-brand-200 bg-brand-50 p-4 text-sm text-brand-900">
                  Editing draft #{editingVersionId}. Saving updates this draft; approved versions stay immutable.
                </p>
              )}
              <section className="mt-8">
                <h3 className="text-lg font-semibold text-ink-950">Saved versions</h3>
                {versions.length === 0 && <p className="mt-2 text-sm text-ink-600">No saved versions for this resume yet.</p>}
                <ul className="mt-3 space-y-3">
                  {versions.map((version) => (
                    <li key={version.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-ink-200 p-4">
                      <div><p className="font-semibold text-ink-900">{version.variant_name} · v{version.version_number}</p><p className="text-sm text-ink-600">{version.job_title} · {version.approval_status}</p><p className="text-xs text-ink-500">{version.content?.template_metadata?.name || "Classic Professional"}</p></div>
                      {version.approval_status === "draft"
                        ? (
                          <div className="flex flex-wrap gap-2">
                            <button type="button" onClick={() => handleEdit(version)} className="rounded-lg border border-ink-300 px-3 py-2 text-sm font-medium">Edit draft</button>
                            <button type="button" onClick={() => handleApprove(version.id)} className="rounded-lg border border-ink-300 px-3 py-2 text-sm font-medium">Candidate approve</button>
                            <button type="button" onClick={() => handleRestore(version.id)} disabled={restoringVersionId === version.id} className="rounded-lg border border-ink-300 px-3 py-2 text-sm font-medium disabled:opacity-50">{restoringVersionId === version.id ? "Restoring..." : "Restore as draft"}</button>
                            <button type="button" onClick={() => handleDelete(version.id)} className="rounded-lg border border-red-300 px-3 py-2 text-sm font-medium text-red-700">Delete draft</button>
                          </div>
                        )
                        : <div className="flex flex-wrap gap-2"><button type="button" onClick={() => handleExport(version.id, "docx")} className="rounded-lg border border-ink-300 px-3 py-2 text-sm font-medium">Export DOCX</button><button type="button" onClick={() => handleExport(version.id, "pdf")} className="rounded-lg border border-ink-300 px-3 py-2 text-sm font-medium">Export PDF</button><button type="button" onClick={() => handleRestore(version.id)} disabled={restoringVersionId === version.id} className="rounded-lg border border-ink-300 px-3 py-2 text-sm font-medium disabled:opacity-50">{restoringVersionId === version.id ? "Restoring..." : "Restore as draft"}</button></div>}
                    </li>
                  ))}
                </ul>
              </section>
            </section>
          )}
        </section>
      </div>
    </main>
  )
}

export default ResumeAILab
