import { memo, useEffect, useMemo, useRef, useState } from "react"
import { Link } from "react-router-dom"
import {
  approveResumeVersion,
  downloadResumeVersion,
  getMyResumes,
  getResumeReview,
  listResumeVersions,
  previewResumeDraft,
  saveResumeVersion,
} from "../services/api"
import "./ResumeAILab.css"

const RESUME_TEMPLATES = [
  { id: "classic_professional", name: "Classic Professional" },
  { id: "modern_minimal", name: "Modern Minimal" },
  { id: "tech_developer", name: "Tech & Developer" },
]

const A4_WIDTH_MM = 210
const A4_HEIGHT_MM = 297
const PAGE_CONTENT_HEIGHT_MM = 263
const BODY_LINE_HEIGHT_MM = 4.8
const HEADING_LINE_HEIGHT_MM = 6
const PAGE_UNIT_GAP_MM = 3
const BODY_LINE_WIDTH = 40
const HEADING_LINE_WIDTH = 32
const MAX_ENTRY_LINES_PER_UNIT = 36
const A4_WIDTH_PX = A4_WIDTH_MM * 96 / 25.4
const A4_HEIGHT_PX = A4_HEIGHT_MM * 96 / 25.4
const TECH_CATEGORY_LABEL = /^(programming languages?|languages?|frameworks?|databases?|libraries|tools?|platforms?|ai\/ml(?: technologies)?|machine learning|technologies|tech(?:nology)? stack):\s*/i

function wrapDocumentText(value, width) {
  const paragraphs = String(value || "").split(/\r?\n/)
  return paragraphs.flatMap((paragraph) => {
    const words = paragraph.trim().split(/\s+/).filter(Boolean)
    if (words.length === 0) return [""]
    const lines = []
    let current = ""
    words.forEach((word) => {
      let remaining = word
      while (remaining.length > width) {
        if (current) {
          lines.push(current)
          current = ""
        }
        lines.push(remaining.slice(0, width))
        remaining = remaining.slice(width)
      }
      if (!remaining) return
      if (!current) current = remaining
      else if (current.length + remaining.length + 1 <= width) {
        current += ` ${remaining}`
      } else {
        lines.push(current)
        current = remaining
      }
    })
    if (current) lines.push(current)
    return lines
  })
}

function createResumeUnits(sections, templateId) {
  const units = []
  sections.forEach((section) => {
    const headingLines = wrapDocumentText(section.heading, HEADING_LINE_WIDTH)
    const centerSection = templateId === "classic_professional"
      && (/contact|personal details|personal information/i.test(section.heading)
        || (section.heading === "Original Content"
          && section.items.some((item) => /@|https?:\/\/|linkedin\.com|\+?\d[\d\s().-]{8,}\d/i.test(item.text))))
    const itemGroups = section.items.flatMap((item) => {
      const lines = wrapDocumentText(item.text, BODY_LINE_WIDTH)
      const groups = []
      for (let index = 0; index < lines.length; index += MAX_ENTRY_LINES_PER_UNIT) {
        groups.push({
          lines: lines.slice(index, index + MAX_ENTRY_LINES_PER_UNIT),
          text: lines.slice(index, index + MAX_ENTRY_LINES_PER_UNIT).join(" "),
        })
      }
      return groups
    })
    const firstItem = itemGroups.shift()
    units.push({
      type: "section",
      heading: section.heading,
      headingLines,
      lines: firstItem?.lines || [],
      text: firstItem?.text || "",
      center: centerSection,
      heightMm: headingLines.length * HEADING_LINE_HEIGHT_MM
        + 1
        + (firstItem?.lines.length || 0) * BODY_LINE_HEIGHT_MM
        + PAGE_UNIT_GAP_MM,
    })
    itemGroups.forEach((item) => {
      units.push({
        type: "entry",
        heading: section.heading,
        lines: item.lines,
        text: item.text,
        center: centerSection,
        heightMm: item.lines.length * BODY_LINE_HEIGHT_MM + PAGE_UNIT_GAP_MM,
      })
    })
  })
  return units
}

function paginateResumeUnits(units) {
  const pages = [[]]
  let pageHeight = 0
  units.forEach((unit, index) => {
    if (pages[pages.length - 1].length
      && pageHeight + unit.heightMm > PAGE_CONTENT_HEIGHT_MM) {
      pages.push([])
      pageHeight = 0
    }
    pages[pages.length - 1].push(index)
    pageHeight += unit.heightMm
  })
  return pages
}

function calculateFitScale(viewport) {
  if (!viewport) return 0.75
  const bounds = viewport.getBoundingClientRect()
  const width = bounds.width || viewport.clientWidth
  const height = bounds.height || viewport.clientHeight
  if (!width || !height) return 0.75
  return Math.max(
    0.3,
    Math.min(1, (width - 32) / A4_WIDTH_PX, (height - 32) / A4_HEIGHT_PX),
  )
}

const ResumePageUnit = memo(function ResumePageUnit({ unit, templateId }) {
  const category = templateId === "tech_developer"
    && /skills|projects/i.test(unit.heading)
    ? TECH_CATEGORY_LABEL.exec(unit.lines[0] || "")
    : null
  return (
    <div className={`resume-page-unit${unit.center ? " resume-page-unit--center" : ""}`}>
      {unit.type === "section" && (
        <h2 className="resume-section-heading">
          {unit.headingLines.map((line, index) => (
            <span className="resume-document-line" key={`${index}-${line}`}>{line || "\u00a0"}</span>
          ))}
        </h2>
      )}
      {unit.lines.length > 0 && (
        <div className="resume-entry" role="group" aria-label={unit.text}>
          {unit.lines.map((line, index) => (
            <span className="resume-document-line" key={`${index}-${line}`}>
              {index === 0 && category
                ? <><strong>{category[0]}</strong>{line.slice(category[0].length)}</>
                : line || "\u00a0"}
            </span>
          ))}
        </div>
      )}
    </div>
  )
})

function ResumeDocumentPreview({ sections, templateId }) {
  const units = useMemo(
    () => createResumeUnits(sections, templateId),
    [sections, templateId],
  )
  const pages = useMemo(() => paginateResumeUnits(units), [units])
  const [zoom, setZoom] = useState(0.8)
  const [isFit, setIsFit] = useState(false)
  const [selectedPage, setSelectedPage] = useState(0)
  const currentPage = Math.min(selectedPage, pages.length - 1)
  const viewportRef = useRef(null)
  const pageRefs = useRef([])

  useEffect(() => {
    const viewport = viewportRef.current
    if (!viewport) return undefined
    const updateFit = () => {
      if (isFit) setZoom(calculateFitScale(viewport))
    }
    if (typeof ResizeObserver === "undefined") {
      window.addEventListener("resize", updateFit)
      return () => window.removeEventListener("resize", updateFit)
    }
    const observer = new ResizeObserver(updateFit)
    observer.observe(viewport)
    return () => observer.disconnect()
  }, [isFit])

  function changeZoom(amount) {
    setIsFit(false)
    setZoom((current) => Math.max(0.5, Math.min(1.5, Math.round((current + amount) * 100) / 100)))
  }

  function fitToPage() {
    const scale = calculateFitScale(viewportRef.current)
    setIsFit(true)
    setZoom(scale)
  }

  function goToPage(index) {
    setSelectedPage(index)
    const page = pageRefs.current[index]
    if (page && viewportRef.current) {
      viewportRef.current.scrollTop = page.offsetTop
    }
  }

  function updateCurrentPage() {
    const viewport = viewportRef.current
    if (!viewport) return
    const viewportBounds = viewport.getBoundingClientRect()
    const viewportCenter = viewportBounds.top + viewportBounds.height / 2
    let nearestPage = 0
    let nearestDistance = Infinity
    pageRefs.current.forEach((page, index) => {
      if (!page) return
      const bounds = page.getBoundingClientRect()
      const distance = Math.abs(bounds.top + bounds.height / 2 - viewportCenter)
      if (distance < nearestDistance) {
        nearestDistance = distance
        nearestPage = index
      }
    })
    setSelectedPage((page) => page === nearestPage ? page : nearestPage)
  }

  return (
    <section className="resume-document-preview" aria-labelledby="resume-document-preview-title">
      <div className="resume-preview-toolbar">
        <div>
          <h3 id="resume-document-preview-title" className="font-semibold text-ink-950">A4 resume preview</h3>
          <p className="text-sm text-ink-600">Preview only. Changing a template does not save a new version.</p>
        </div>
        <div className="resume-preview-controls" role="group" aria-label="Resume preview controls">
          <button type="button" aria-label="Zoom out" onClick={() => changeZoom(-0.1)} disabled={zoom <= 0.5}>−</button>
          <output aria-label="Zoom level">{Math.round(zoom * 100)}%</output>
          <button type="button" aria-label="Zoom in" onClick={() => changeZoom(0.1)} disabled={zoom >= 1.5}>+</button>
          <button type="button" aria-label="Reset zoom" onClick={() => { setIsFit(false); setZoom(1) }}>Reset</button>
          <button type="button" aria-label="Fit to page" onClick={fitToPage}>Fit</button>
        </div>
      </div>
      <div className="resume-preview-page-navigation">
        <button type="button" aria-label="Previous page" onClick={() => goToPage(currentPage - 1)} disabled={currentPage === 0}>Previous page</button>
        <span aria-live="polite">Page {currentPage + 1} of {pages.length}</span>
        <button type="button" aria-label="Next page" onClick={() => goToPage(currentPage + 1)} disabled={currentPage >= pages.length - 1}>Next page</button>
      </div>
      <div className="resume-preview-viewport" role="region" aria-label="A4 resume document" ref={viewportRef} onScroll={updateCurrentPage}>
        <div className="resume-preview-pages">
          {pages.map((page, pageIndex) => (
            <div
              className="resume-page-shell"
              key={`page-${pageIndex}`}
              ref={(node) => { pageRefs.current[pageIndex] = node }}
              style={{ width: `${A4_WIDTH_MM * zoom}mm`, height: `${A4_HEIGHT_MM * zoom}mm` }}
            >
              <article
                className={`resume-a4-page resume-a4-page--${templateId.replaceAll("_", "-")}`}
                data-testid={`resume-page-${pageIndex + 1}`}
                data-template={templateId}
                aria-label={`Resume page ${pageIndex + 1}`}
                style={{
                  width: `${A4_WIDTH_MM}mm`,
                  height: `${A4_HEIGHT_MM}mm`,
                  transform: `scale(${zoom})`,
                }}
              >
                <div className="resume-page-content">
                  {page.map((unitIndex) => (
                    <ResumePageUnit
                      key={`${unitIndex}-${units[unitIndex].type}`}
                      unit={units[unitIndex]}
                      templateId={templateId}
                    />
                  ))}
                </div>
                <footer className="resume-page-number">Page {pageIndex + 1} of {pages.length}</footer>
              </article>
            </div>
          ))}
        </div>
      </div>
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
  const [variantName, setVariantName] = useState("Tailored draft")
  const [templateId, setTemplateId] = useState("classic_professional")
  const [preview, setPreview] = useState(null)
  const [sections, setSections] = useState([])
  const [versions, setVersions] = useState([])
  const [tailorLoading, setTailorLoading] = useState(false)
  const [versionLoading, setVersionLoading] = useState(false)
  const [tailorError, setTailorError] = useState("")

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

  async function handlePreview(event) {
    event.preventDefault()
    setTailorError("")
    setPreview(null)
    setTailorLoading(true)
    try {
      const result = await previewResumeDraft({
        sourceResumeId: selectedId,
        jobDescription,
      })
      setPreview(result)
      setSections(result.sections || [])
    } catch (err) {
      setTailorError(err.message || "Could not create a source-grounded draft.")
    } finally {
      setTailorLoading(false)
    }
  }

  async function handleSaveVersion() {
    setTailorError("")
    setVersionLoading(true)
    try {
      await saveResumeVersion({
        sourceResumeId: selectedId,
        jobDescription,
        variantName,
        templateId,
        sections: sections.map((section) => ({
          heading: section.heading,
          items: section.items.map((item) => ({ text: item.text })),
        })),
      })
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

  async function handleExport(versionId, format) {
    setTailorError("")
    try {
      await downloadResumeVersion(versionId, format)
    } catch (err) {
      setTailorError(err.message || "Could not export this version.")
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
                <label className="block text-sm font-medium text-ink-700">
                  Job description
                  <textarea value={jobDescription} onChange={(event) => setJobDescription(event.target.value)} minLength={30} maxLength={20000} rows={6} className="mt-1 block w-full rounded-xl border border-ink-200 px-3 py-2.5" placeholder="Paste at least 30 characters from the target job..." />
                </label>
                <button type="submit" disabled={!selectedId || jobDescription.trim().length < 30 || tailorLoading} className="min-h-11 rounded-xl bg-brand-700 px-5 py-2.5 text-sm font-semibold text-white disabled:opacity-50">{tailorLoading ? "Preparing draft..." : "Preview tailored draft"}</button>
              </form>

              {tailorError && <p role="alert" className="mt-4 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{tailorError}</p>}
              {tailorLoading && <p role="status" className="mt-4 text-sm text-ink-600">Selecting source sections...</p>}

              {preview && (
                <div className="mt-6 space-y-5">
                  <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
                    <strong>Factual warning:</strong> {preview.factual_warning}
                  </div>
                  {preview.analysis && <p className="text-sm text-ink-600">Source text comparison score: {preview.analysis.overall_score ?? "not available"} / 100. This is not a hiring prediction.</p>}
                  <label className="block max-w-md text-sm font-medium text-ink-700">
                    Saved version name
                    <input value={variantName} onChange={(event) => setVariantName(event.target.value)} maxLength={80} className="mt-1 block w-full rounded-xl border border-ink-200 px-3 py-2.5" />
                  </label>
                  <div className="block max-w-md text-sm font-medium text-ink-700">
                    <label htmlFor="resume-template">Resume template</label>
                    <select id="resume-template" aria-describedby="resume-template-help" value={templateId} onChange={(event) => setTemplateId(event.target.value)} className="mt-1 block w-full rounded-xl border border-ink-200 bg-white px-3 py-2.5">
                      {RESUME_TEMPLATES.map((template) => <option key={template.id} value={template.id}>{template.name}</option>)}
                    </select>
                    <p id="resume-template-help" className="mt-1 text-xs font-normal text-ink-500">The template changes document styling, not your source evidence or factual review.</p>
                  </div>
                  <ResumeDocumentPreview sections={sections} templateId={templateId} />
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
                                </div>
                              ))}
                            </div>
                          </fieldset>
                        ))}
                      </div>
                    </section>
                  </div>
                  <button type="button" onClick={handleSaveVersion} disabled={versionLoading} className="min-h-11 rounded-xl bg-brand-700 px-5 py-2.5 text-sm font-semibold text-white disabled:opacity-50">{versionLoading ? "Saving..." : "Save named version"}</button>
                </div>
              )}

              <section className="mt-8">
                <h3 className="text-lg font-semibold text-ink-950">Saved versions</h3>
                {versions.length === 0 && <p className="mt-2 text-sm text-ink-600">No saved versions for this resume yet.</p>}
                <ul className="mt-3 space-y-3">
                  {versions.map((version) => (
                    <li key={version.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-ink-200 p-4">
                      <div><p className="font-semibold text-ink-900">{version.variant_name} · v{version.version_number}</p><p className="text-sm text-ink-600">{version.job_title} · {version.approval_status}</p><p className="text-xs text-ink-500">{version.content?.template_metadata?.name || "Classic Professional"}</p></div>
                      {version.approval_status === "draft"
                        ? <button type="button" onClick={() => handleApprove(version.id)} className="rounded-lg border border-ink-300 px-3 py-2 text-sm font-medium">Candidate approve</button>
                        : <div className="flex gap-2"><button type="button" onClick={() => handleExport(version.id, "docx")} className="rounded-lg border border-ink-300 px-3 py-2 text-sm font-medium">Export DOCX</button><button type="button" onClick={() => handleExport(version.id, "pdf")} className="rounded-lg border border-ink-300 px-3 py-2 text-sm font-medium">Export PDF</button></div>}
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
