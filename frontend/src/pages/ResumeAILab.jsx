import { useCallback, useEffect, useRef, useState } from "react"
import { Link } from "react-router-dom"
import {
  approveResumeVersion,
  analyzeResumeRequirements,
  downloadResumeVersion,
  getMyResumes,
  getAvailableJobDetails,
  getJobDetails,
  getResumeReview,
  listResumeVersions,
  deleteResumeVersion,
  previewResumeDraft,
  previewResumePdf,
  previewVersionPdf,
  saveResumeVersion,
  updateResumeVersion,
} from "../services/api"
import "./ResumeAILab.css"
import ResumeGenerator from "../components/ResumeGenerator"
import ResumeSuggestions from "../components/ResumeSuggestions"
import useDraftHistory from "../hooks/useDraftHistory"
import ExtractedResumeReview from "../components/ExtractedResumeReview"
import ResumeRequirements from "../components/ResumeRequirements"
import ResumeQuality from "../components/ResumeQuality"
import ResumeTemplateStudio from "../components/ResumeTemplateStudio"
import { DEFAULT_DESIGN } from "../utils/resumeTemplates"
import { requirementSnapshot } from "../utils/resumeRequirements"

const TEMPLATE_ID = "modern_professional"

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
          <h3 id="resume-document-preview-title" className="font-semibold text-ink-950">Server resume preview</h3>
          <p className="text-sm text-ink-600">Server-rendered pagination. The saved-version preview matches its PDF download.</p>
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
          Refresh to render this draft with the export engine. The instant text layout below is approximate.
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
            title="Resume PDF preview"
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
  const [jobContext] = useState(() => Object.fromEntries(new URLSearchParams(window.location.search)))
  const [resumes, setResumes] = useState([])
  const [selectedId, setSelectedId] = useState("")
  const [review, setReview] = useState(null)
  const [loading, setLoading] = useState(true)
  const [libraryError, setLibraryError] = useState("")
  const [reviewError, setReviewError] = useState(null)
  const [jobDescription, setJobDescription] = useState("")
  const jobDescriptionEdited = useRef(false)
  const targetRoleEdited = useRef(false)
  const [inputMode, setInputMode] = useState("source_resume")
  const [targetRole, setTargetRole] = useState("")
  const [targetDomain, setTargetDomain] = useState("")
  const [confirmedExtractedContacts, setConfirmedExtractedContacts] = useState(null)
  const [editingVersionId, setEditingVersionId] = useState(null)
  const [variantName, setVariantName] = useState("Tailored draft")
  const [preview, setPreview] = useState(null)
  const [pdfPreview, setPdfPreview] = useState(null)
  const [pdfLoading, setPdfLoading] = useState(false)
  const [pdfError, setPdfError] = useState("")
  const [requirementsResult, setRequirementsResult] = useState(null)
  const { sections, header, setHeader, setSections, resetSections, summaryState: draftSummary, design, templateId, setDesign, setTemplateId, changeDesign: recordDesign, confirmedFacts, setConfirmedFacts, applyGeneration, undo, redo, canUndo, canRedo } = useDraftHistory(DEFAULT_DESIGN, TEMPLATE_ID)
  const [autosave, setAutosave] = useState(false)
  const [autosaveStatus, setAutosaveStatus] = useState("")
  const [versions, setVersions] = useState([])
  const [tailorLoading, setTailorLoading] = useState(false)
  const [versionLoading, setVersionLoading] = useState(false)
  const [tailorError, setTailorError] = useState("")
  const [savedPreviewId, setSavedPreviewId] = useState(null)
  const [savedPdf, setSavedPdf] = useState(null)
  const pdfRequest = useRef(0)
  const savedPdfRequest = useRef(0)
  const autosaveQueue = useRef(Promise.resolve())
  const applicationState = JSON.stringify({
    sourceResumeId: selectedId,
    jobDescription,
    inputMode,
    targetRole,
    targetDomain,
    confirmedFacts,
    confirmedExtractedContacts,
    design,
    templateId,
    header,
    sections: sections.map(section => ({
      heading: section.heading,
      items: section.items.map(item => ({ text: item.text })),
    })),
  })
  const latestApplicationState = useRef(applicationState)
  useEffect(() => {
    latestApplicationState.current = applicationState
  }, [applicationState])

  useEffect(() => {
    let active = true
    getMyResumes()
      .then((data) => {
        if (!active) return
        const items = data.resumes || []
        setResumes(items)
        if (items.length) setSelectedId(String(items.find(item => String(item.resume_id) === jobContext.resume_id)?.resume_id || items[0].resume_id))
      })
      .catch((err) => {
        if (active) setLibraryError(err.message || "Could not load your resumes.")
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => { active = false }
  }, [jobContext.resume_id])

  useEffect(() => {
    if (!jobContext.external_job_id || !selectedId || selectedId !== jobContext.resume_id) return undefined
    let active = true
    getJobDetails(jobContext.external_job_id, selectedId).then(job => {
      if (active) setJobDescription(job.description || "")
    }).catch(err => { if (active) setTailorError(err.message || "Could not load target job.") })
    return () => { active = false }
  }, [jobContext, selectedId])

  useEffect(() => {
    if (!jobContext.job_posting_id) return undefined
    let active = true
    getAvailableJobDetails(jobContext.job_posting_id).then(job => {
      if (!active) return
      if (!jobDescriptionEdited.current) setJobDescription(job.description || "")
      if (!targetRoleEdited.current) setTargetRole((job.title || "").slice(0, 80))
    }).catch(err => {
      if (active) setTailorError(err.message || "Could not load the selected job posting.")
    })
    return () => { active = false }
  }, [jobContext])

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
  useEffect(() => () => {
    if (savedPdf?.url) URL.revokeObjectURL(savedPdf.url)
  }, [savedPdf])

  async function reviewSavedVersion(id) {
    const requestId = ++savedPdfRequest.current
    setTailorError("")
    try {
      const result = await previewVersionPdf(id)
      if (requestId !== savedPdfRequest.current) return
      setSavedPdf({ ...result, url: URL.createObjectURL(result.blob) })
      setSavedPreviewId(id)
    } catch (err) { if (requestId === savedPdfRequest.current) setTailorError(err.message || "Could not preview this saved version.") }
  }

  const loadServerPdf = useCallback(async (draftSections = sections, draftHeader = header) => {
    if (!selectedId) return
    const requestId = ++pdfRequest.current
    setPdfLoading(true)
    setPdfError("")
    try {
      const result = await previewResumePdf({
        sourceResumeId: selectedId,
        ...(confirmedFacts.length ? {confirmedFacts} : {}),
        jobDescription,
        inputMode,
        targetRole,
        targetDomain,
        templateId, design,
        ...(draftHeader?.name?.trim() ? { header: draftHeader } : {}),
        ...(draftSections.length ? { sections: draftSections.map(section => ({ heading: section.heading, items: section.items.map(item => ({ text: item.text })) })) } : {}),
      })
      if (requestId !== pdfRequest.current) return
      const url = URL.createObjectURL(result.blob)
      setPdfPreview({ ...result, url })
    } catch (err) {
      if (requestId === pdfRequest.current) setPdfError(err.message || "Could not render the resume PDF.")
    } finally {
      if (requestId === pdfRequest.current) setPdfLoading(false)
    }
  }, [selectedId, confirmedFacts, jobDescription, inputMode, targetRole, targetDomain, templateId, design, sections, header])

  useEffect(() => {
    if (!preview || !sections.length) return
    const requestCounter = pdfRequest
    const timer = setTimeout(() => { loadServerPdf() }, 900)
    return () => { clearTimeout(timer); ++requestCounter.current }
  }, [preview, sections, loadServerPdf])

  async function handlePreview(event) {
    event.preventDefault()
    setTailorError("")
    setPreview(null)
    setRequirementsResult(null)
    setTailorLoading(true)
    try {
      const result = await previewResumeDraft({
        sourceResumeId: selectedId,
        ...(confirmedFacts.length ? {confirmedFacts} : {}),
        jobDescription,
        inputMode,
        targetRole,
        targetDomain,
      })
      const draftHeader = {
        ...(result.header || { name: "", contact_lines: [] }),
        ...(confirmedExtractedContacts !== null ? { contact_lines: confirmedExtractedContacts } : {}),
      }
      const draft = { ...result, header: draftHeader }
      setPreview(draft)
      resetSections(result.sections || [], {
        summary: result.summary || null,
        needsInput: result.needs_input || [],
      }, draftHeader)
      setPdfPreview(null)
      setPdfError("")
      setEditingVersionId(null)
      await loadServerPdf(result.sections || [], draftHeader)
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
      await autosaveQueue.current
      const payloadSections = sections.map((section) => ({
        heading: section.heading,
        items: section.items.map((item) => ({ text: item.text })),
      }))
      if (editingVersionId) {
        await updateResumeVersion(editingVersionId, {
          sections: payloadSections,
          variantName, templateId, design,
          ...(header.name?.trim() ? { header } : {}),
        })
        setEditingVersionId(null)
      } else {
        await saveResumeVersion({
          sourceResumeId: selectedId,
        ...(confirmedFacts.length ? {confirmedFacts} : {}),
          jobDescription,
          inputMode,
          targetRole,
          targetDomain,
          variantName,
          templateId, design,
          ...(header.name?.trim() ? { header } : {}),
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
    if (editingVersionId === versionId) {
      setTailorError("Save your edits and review the saved version before approving.")
      return
    }
    if (!window.confirm("I have reviewed this resume and confirm that all statements are accurate. Approve this version?")) return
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
    ++pdfRequest.current
    setPdfLoading(false)
    setEditingVersionId(version.id)
    setConfirmedFacts(version.content?.confirmed_facts || [])
    setVariantName(version.variant_name)
    setTemplateId(version.content?.template_metadata?.id || "classic_professional")
    setDesign({...DEFAULT_DESIGN,...version.content?.design})
    setJobDescription(version.job_description || "")
    setInputMode(version.content?.provenance?.input_mode || "source_resume")
    setTargetRole(version.content?.provenance?.target?.role || "")
    setTargetDomain(version.content?.provenance?.target?.domain || "")
    setConfirmedExtractedContacts(version.content?.header?.contact_lines ?? null)
    setPdfPreview(null)
    setPreview(null)
    setRequirementsResult(null)
    resetSections(
      (version.content?.sections || []).map((section) => ({
        heading: section.heading,
        items: (section.items || []).map((item) => ({
          text: item.text,
          support_status: item.support_status,
          evidence: item.evidence || [],
        })),
      })),
      {
        summary: version.content?.summary || null,
        needsInput: version.content?.summary?.status === "needs_input"
          ? [{ section: "PROFESSIONAL SUMMARY", reason: "Review the summary before export." }]
          : [],
      },
      version.content?.header || { name: "", contact_lines: [] },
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

  function updateDraftItem(sectionIndex, itemIndex, value) {
    setRequirementsResult(null)
    ++pdfRequest.current
    setPdfLoading(false)
    setPdfPreview(null)
    setPdfError("Draft changed. Refresh the PDF preview to render your edits.")
    setSections((current) => current.map((section, index) => (
      index !== sectionIndex
        ? section
        : {
            ...section,
            items: section.items.map((item, row) => (
              row === itemIndex
                ? {
                    ...item,
                    text: value,
                    ...(item.text !== value && item.support_status === "user_confirmed"
                      ? { support_status: "requires_confirmation", evidence: [] }
                      : {}),
                  }
                : item
            )),
          }
    )))
  }

  async function applyGeneratedContent(generated, scope, header) {
    const applicationStateAtStart = latestApplicationState.current
    const additions = generated.flatMap(section => section.items
      .filter(item => item.requires_confirmation && item.confirmed)
      .map(item => ({
        text: item.text,
        section: section.heading,
        confirmed: true,
        origin: "ai_review",
        supporting_quotes: item.evidence.map(source => source.text),
      })))
    const reviewed = generated.map(section => ({
      ...section,
      items: section.items.map(item => ({
        ...item,
        support_status: item.requires_confirmation ? "user_confirmed" : "source_match",
        evidence: [
          ...(item.requires_confirmation && item.confirmed
            ? [{ source_type: "user_confirmation", excerpt: item.text }]
            : []),
          ...item.evidence.map(source => ({
            source_type: source.status === "user_confirmed" ? "user_confirmation" : "source_resume",
            excerpt: source.text,
          })),
        ],
      })),
    }))
    const nextSections = scope
      ? sections.map(section => section.heading === scope ? reviewed[0] : section)
      : reviewed
    const nextFacts = [...confirmedFacts, ...additions].filter((fact, index, all) =>
      all.findIndex(other => other.text === fact.text && other.section === fact.section) === index)
    const requestContext = {
      sourceResumeId: selectedId,
      jobDescription,
      inputMode,
      targetRole,
      targetDomain,
      confirmedFacts: nextFacts,
      design,
    }
    const requestSections = nextSections.map(section => ({
      heading: section.heading,
      items: section.items.map(item => ({ text: item.text })),
    }))
    const requestSnapshot = requirementSnapshot(requestContext, nextSections)

    let analyzedRequirements
    try {
      analyzedRequirements = await analyzeResumeRequirements({
        ...requestContext,
        sections: requestSections,
      })
    } catch (error) {
      throw new Error(`The server could not validate the reviewed claims, so nothing was applied. ${error.message}`, { cause: error })
    }
    if (latestApplicationState.current !== applicationStateAtStart) {
      throw new Error("The draft changed while the claims were being validated. Nothing was applied; review the current draft and try again.")
    }

    const summarySection = nextSections.find(section => section.heading.toLowerCase().includes("summary"))
    const summaryText = summarySection?.items.map(item => item.text).join(" ")
    const nextSummaryState = summarySection
      ? {
          summary: {
            status: summaryText ? "grounded" : "needs_input",
            source: "ai_review",
            text: summaryText,
            disclosure: "AI-generated and reviewed by you.",
          },
          needsInput: draftSummary.needsInput.filter(entry =>
            !entry.section?.toLowerCase().includes("summary")),
        }
      : scope
        ? draftSummary
        : {
            summary: { status: "needs_input", source: "ai_review", text: "" },
            needsInput: [
              ...draftSummary.needsInput.filter(entry =>
                !entry.section?.toLowerCase().includes("summary")),
              {
                section: "PROFESSIONAL SUMMARY",
                reason: "Include a reviewed professional summary before saving or approving this resume.",
              },
            ],
          }
    applyGeneration(nextSections, additions, nextSummaryState, header)
    ++pdfRequest.current
    setPdfPreview(null)
    setPdfLoading(false)
    setPdfError("")
    setPreview(current => ({
      ...current,
      header: current?.header || header,
      factual_warning: "AI-generated content has been reviewed. Candidate-confirmed statements retain separate provenance; verify every statement against your experience.",
    }))
    setRequirementsResult({ ...analyzedRequirements, snapshot: requestSnapshot })
    setEditingVersionId(null)
    setAutosave(false)
    setAutosaveStatus("Generated content is a new draft. Save a named version to persist your review and confirmations.")
    const focusResumeStudio = () => {
      const studio = document.getElementById("resume-studio")
      studio?.scrollIntoView?.({ behavior: "smooth", block: "start" })
      studio?.focus?.({ preventScroll: true })
    }
    if (typeof window.requestAnimationFrame === "function") {
      window.requestAnimationFrame(focusResumeStudio)
    } else {
      window.setTimeout(focusResumeStudio, 0)
    }
  }

  function recordRequirementFact(fact) {
    setRequirementsResult(null)
    const preferred = fact.candidate_status === "project_support" ? /project/i
      : fact.candidate_status === "education_support" ? /education/i
        : /skill/i
    const existing = sections.find(section => preferred.test(section.heading))
    const confirmed = {...fact, section:existing?.heading || fact.section}
    setConfirmedFacts(current=>[...current.filter(item=>item.text!==confirmed.text),confirmed])
  }

  function changeDesign(id, next) {
    setRequirementsResult(null)
    recordDesign(id, next); ++pdfRequest.current; setPdfPreview(null); setPdfLoading(false)
  }
  function changeSections(next) {
    setRequirementsResult(null)
    setSections(next); ++pdfRequest.current; setPdfPreview(null); setPdfLoading(false)
  }
  function changeHeader(next) {
    setRequirementsResult(null)
    setHeader(next)
    setConfirmedExtractedContacts(next.contact_lines ?? [])
    ++pdfRequest.current
    setPdfPreview(null)
    setPdfLoading(false)
  }
  function updateConfirmedFacts(value, contactLines = null) {
    setRequirementsResult(null)
    setConfirmedFacts(value)
    setConfirmedExtractedContacts(contactLines)
  }
  useEffect(() => {
    if (!autosave || !editingVersionId || versionLoading) return
    let active=true
    const timer=setTimeout(()=>{
      autosaveQueue.current=autosaveQueue.current.then(async()=>{
      if(!active) return
      try {
        await updateResumeVersion(editingVersionId,{sections:sections.map(s=>({heading:s.heading,items:s.items.map(i=>({text:i.text}))})),variantName,templateId,design,...(header.name?.trim()?{header}:{})})
        if(active) setAutosaveStatus("Draft autosaved. Approval is still required.")
      } catch(error) { if(active) setAutosaveStatus(`Autosave failed: ${error.message}`) }
      })
    },1500)
    return ()=>{active=false;clearTimeout(timer)}
  },[autosave,editingVersionId,sections,variantName,templateId,design,header,versionLoading])

  const currentReviewError = reviewError?.resumeId === selectedId
    ? reviewError.message
    : ""
  const isReviewLoading = Boolean(selectedId)
    && !currentReviewError
    && String(review?.resume_id) !== selectedId
  const requirementContext = {
    sourceResumeId: selectedId,
    jobDescription,
    inputMode,
    targetRole,
    targetDomain,
    confirmedFacts,
    design,
  }
  const currentRequirements = requirementsResult
  const sourceStepComplete = Boolean(selectedId && !loading && !currentReviewError && String(review?.resume_id) === selectedId)
  const targetStepComplete = inputMode === "source_resume"
    ? jobDescription.trim().length >= 30
    : inputMode === "target_role"
      ? Boolean(targetRole.trim() || targetDomain.trim())
      : true
  const draftStepComplete = Boolean(preview || editingVersionId)
  const workflowHasResume = Boolean(!loading && !libraryError && resumes.length > 0)
  const workflowSteps = [
    { label: "Source resume", href: "#resume-source", available: true, complete: sourceStepComplete },
    { label: "Job target", href: "#resume-analysis", available: workflowHasResume, complete: targetStepComplete },
    { label: "Generate & review", href: "#resume-generator", available: workflowHasResume, complete: draftStepComplete },
    { label: "Edit & style", href: "#resume-studio", available: draftStepComplete, complete: Boolean(draftStepComplete && pdfPreview?.url) },
    { label: "Approve & export", href: "#resume-versions", available: workflowHasResume, complete: versions.some(version => version.approval_status === "approved") },
  ]
  const firstIncompleteStep = workflowSteps.findIndex(step => !step.complete)
  const currentWorkflowStep = firstIncompleteStep < 0 ? workflowSteps.length - 1 : firstIncompleteStep

  return (
    <main className="min-h-[calc(100vh-64px)] bg-canvas px-4 py-8 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-[1600px]">
        <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-brand-700">CareerMatch AI · Resume workspace</p>
            <h1 className="mt-2 text-3xl font-bold tracking-tight text-ink-950 sm:text-4xl">Resume AI Lab</h1>
            <p className="mt-2 max-w-2xl text-ink-600">Review the original source, create an editable source-grounded draft, and approve a named version before export.</p>
          </div>
          <div className="flex flex-wrap gap-2">
            {jobContext.job_posting_id && jobContext.return_to === "/applications" && (
              <Link to="/applications" className="inline-flex min-h-11 items-center rounded-full border border-brand-300 bg-white px-5 py-2.5 text-sm font-semibold text-brand-800 hover:bg-brand-50">Return to application review</Link>
            )}
            <Link to="/upload-resume" className="inline-flex min-h-11 items-center rounded-full bg-brand-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-brand-800">Upload another resume</Link>
          </div>
        </div>

        <nav aria-label="Resume building workflow" className="mb-6 rounded-2xl border border-ink-200 bg-white p-4 shadow-sm sm:p-5">
          <ol className="grid gap-2 sm:grid-cols-5">
            {workflowSteps.map((step, index) => {
              const current = index === currentWorkflowStep
              const className = `block min-h-16 rounded-xl border p-3 transition-colors ${current ? "border-brand-700 bg-brand-50 text-brand-950" : step.complete ? "border-emerald-200 bg-emerald-50 text-emerald-950" : "border-ink-200 text-ink-700 hover:bg-canvas"} ${step.available ? "" : "cursor-not-allowed opacity-50"}`
              return <li key={step.href}>
                {step.available
                  ? <a href={step.href} aria-current={current ? "step" : undefined} className={className}>
                      <span className="flex items-center justify-between gap-2 text-sm font-semibold"><span>{index + 1}. {step.label}</span><span className="text-[10px] uppercase tracking-wide">{step.complete ? "Done" : current ? "Current" : "Next"}</span></span>
                    </a>
                  : <span aria-disabled="true" className={className} title="Complete the earlier steps to unlock this destination">
                      <span className="flex items-center justify-between gap-2 text-sm font-semibold"><span>{index + 1}. {step.label}</span><span className="text-[10px] uppercase tracking-wide">Locked</span></span>
                    </span>}
              </li>
            })}
          </ol>
        </nav>

        <section id="resume-source" className="scroll-mt-24 rounded-2xl border border-ink-200 bg-white p-5 shadow-sm sm:p-7">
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
              <select value={selectedId} onChange={(event) => { ++pdfRequest.current; ++savedPdfRequest.current; setPdfLoading(false); setSelectedId(event.target.value); setConfirmedFacts([]); setConfirmedExtractedContacts(null); setRequirementsResult(null); setPreview(null); resetSections([]); setEditingVersionId(null); setPdfPreview(null); setSavedPdf(null); setSavedPreviewId(null); setVersions([]) }} disabled={loading || tailorLoading || versionLoading || pdfLoading || resumes.length === 0} className="mt-1 block w-full min-w-0 max-w-full rounded-xl border border-ink-200 bg-white px-3 py-2.5 text-sm sm:w-auto sm:min-w-64">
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
                {review.extraction && <ExtractedResumeReview key={review.resume_id} extraction={review.extraction} onConfirm={updateConfirmedFacts} />}
              </section>
              <aside className="space-y-5">
                <section className="rounded-xl border border-ink-200 p-4">
                  <h3 className="font-semibold text-ink-950">Detected skills</h3>
                  <p className="mt-1 text-xs text-ink-500">Parser outputs are not independently verified claims.</p>
                  <ul aria-label="Detected skills" className="mt-3 flex flex-wrap gap-2">
                    {(review.skills || []).length ? review.skills.map((skill) => <li key={skill} className="rounded-full border border-ink-200 bg-white px-3 py-1.5 text-sm text-ink-800">{({c:"C","c++":"C++","c#":"C#",kotlin:"Kotlin",sql:"SQL"})[skill] || skill}</li>) : <li className="text-sm text-ink-600">No skills were detected.</li>}
                  </ul>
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
            <section id="resume-analysis" className="mt-8 scroll-mt-24 border-t border-ink-200 pt-7">
              <h2 className="text-xl font-semibold text-ink-950">Tailor using source evidence</h2>
              <p className="mt-1 text-sm text-ink-600">Paste a job description. The draft reorders exact source lines; it does not generate new candidate claims.</p>
              <form onSubmit={handlePreview} className="mt-4 space-y-4">
                <div className="block max-w-md text-sm font-medium text-ink-700">
                  <label htmlFor="resume-input-mode">Draft source</label>
                  <select id="resume-input-mode" value={inputMode} onChange={(event) => { setRequirementsResult(null); setInputMode(event.target.value); setEditingVersionId(null) }} className="mt-1 block w-full rounded-xl border border-ink-200 bg-white px-3 py-2.5">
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
                      <input value={targetRole} onChange={(event) => { targetRoleEdited.current = true; setRequirementsResult(null); setTargetRole(event.target.value) }} maxLength={80} className="mt-1 block w-full rounded-xl border border-ink-200 px-3 py-2.5" placeholder="Data Platform Engineer" />
                    </label>
                    <label className="block text-sm font-medium text-ink-700">
                      Target domain (optional)
                      <input value={targetDomain} onChange={(event) => { setRequirementsResult(null); setTargetDomain(event.target.value) }} maxLength={80} className="mt-1 block w-full rounded-xl border border-ink-200 px-3 py-2.5" placeholder="Fintech" />
                    </label>
                  </div>
                )}
                <label className="block text-sm font-medium text-ink-700">
                  Job description {inputMode === "source_resume" ? "" : "(optional)"}
                  <textarea value={jobDescription} onChange={(event) => { jobDescriptionEdited.current = true; setRequirementsResult(null); setJobDescription(event.target.value) }} maxLength={20000} rows={6} className="mt-1 block w-full rounded-xl border border-ink-200 px-3 py-2.5" placeholder={inputMode === "source_resume" ? "Paste at least 30 characters from the target job..." : "Optional: paste a job description to tailor the wording."} />
                </label>
                <button type="submit" disabled={!selectedId || tailorLoading || (inputMode === "source_resume" && jobDescription.trim().length < 30) || (inputMode === "target_role" && !targetRole.trim() && !targetDomain.trim())} className="min-h-11 rounded-xl bg-brand-700 px-5 py-2.5 text-sm font-semibold text-white disabled:opacity-50">{tailorLoading ? "Preparing draft..." : "Preview draft"}</button>
              </form>

              <div id="resume-generator" className="scroll-mt-24">
                <ResumeGenerator context={{sourceResumeId:selectedId,jobDescription,inputMode,targetRole,targetDomain,confirmedFacts}} sections={sections} onApply={applyGeneratedContent} />
              </div>

              {tailorError && <p role="alert" className="mt-4 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{tailorError}</p>}
              {tailorLoading && <p role="status" className="mt-4 text-sm text-ink-600">Selecting source sections...</p>}

              {(preview || editingVersionId) && (
                <div className="mt-6 space-y-5">
                  {preview?.factual_warning && (
                    <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
                      <strong>Factual warning:</strong> {preview.factual_warning}
                    </div>
                  )}
                  {draftSummary.summary && (
                    <p className="text-sm text-ink-600">
                      Professional summary: {draftSummary.summary.status === "grounded"
                        ? draftSummary.summary.source === "ai_review"
                          ? `AI-generated and reviewed by you — ${draftSummary.summary.text}`
                          : `generated deterministically (not AI) — ${draftSummary.summary.text}`
                        : "needs more profile information before export."}
                    </p>
                  )}
                  {draftSummary.needsInput.length > 0 && (
                    <ul role="alert" className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
                      {draftSummary.needsInput.map((entry) => <li key={entry.section}>{entry.section}: {entry.reason}</li>)}
                    </ul>
                  )}
                  <ResumeRequirements context={requirementContext} sections={sections} onConfirmFact={recordRequirementFact} onAnalysis={setRequirementsResult} resultOverride={requirementsResult} />
                  <ResumeQuality sections={sections} analysis={preview?.analysis} design={design} requirements={currentRequirements} />
                  <label className="block max-w-md text-sm font-medium text-ink-700">
                    Saved version name
                    <input value={variantName} onChange={(event) => setVariantName(event.target.value)} maxLength={80} className="mt-1 block w-full rounded-xl border border-ink-200 px-3 py-2.5" />
                  </label>
                  <ResumeSuggestions key={JSON.stringify([selectedId, editingVersionId, preview?.source_filename, jobDescription, inputMode, targetRole, targetDomain])} context={{ sourceResumeId: selectedId, jobDescription, inputMode, targetRole, targetDomain, confirmedFacts }} sections={sections} onAccept={updateDraftItem} onReorder={changeSections} />
                  <div className="flex gap-3" role="group" aria-label="Draft history"><button type="button" disabled={!canUndo} className="min-h-11 rounded-lg border border-ink-300 px-4 disabled:opacity-40" onClick={() => { setRequirementsResult(null); undo(); ++pdfRequest.current; setPdfPreview(null); setPdfLoading(false) }}>Undo edit</button><button type="button" disabled={!canRedo} className="min-h-11 rounded-lg border border-ink-300 px-4 disabled:opacity-40" onClick={() => { setRequirementsResult(null); redo(); ++pdfRequest.current; setPdfPreview(null); setPdfLoading(false) }}>Redo edit</button></div>
                  <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={autosave} onChange={e=>setAutosave(e.target.checked)} />Autosave while editing an existing draft</label>
                  <p role="status" className="text-xs text-ink-600">{autosaveStatus || "Save a named version first, then choose Edit draft to enable persistent autosave."}</p>
                  <div id="resume-studio" role="region" aria-label="Resume Studio" tabIndex={-1} className="scroll-mt-24">
                  <ResumeTemplateStudio templateId={templateId} design={design} onDesign={changeDesign} sections={sections} onSections={changeSections} onEdit={updateDraftItem} header={header} onHeader={changeHeader} name={preview?.header?.name || versions.find(v=>v.id===editingVersionId)?.content?.header?.name || "Your resume"} contacts={preview?.header?.contact_lines || versions.find(v=>v.id===editingVersionId)?.content?.header?.contact_lines || []} serverPreview={<ResumeDocumentPreview
                    preview={pdfPreview}
                    loading={pdfLoading}
                    error={pdfError}
                    onRefresh={() => loadServerPdf()}
                  />} />
                  </div>
                  <section aria-label="Live draft text preview" className="rounded-xl border border-brand-200 bg-brand-50 p-5">
                    <h3 className="font-semibold">Live draft text</h3>
                    <p className="text-xs text-ink-600">Updates as you edit. Refresh the server PDF to review final page layout.</p>
                    {sections.map((section, index) => <div key={index} className="mt-3"><h4 className="font-semibold">{section.heading}</h4>{section.items.map((item, i) => <p key={i} className="mt-1 whitespace-pre-wrap text-sm">{item.text}</p>)}</div>)}
                  </section>
                  <details><summary>Original source (read only)</summary><pre className="max-h-80 overflow-auto whitespace-pre-wrap text-sm">{review?.extracted_text}</pre></details>
                  <button type="button" onClick={handleSaveVersion} disabled={versionLoading} className="min-h-11 rounded-xl bg-brand-700 px-5 py-2.5 text-sm font-semibold text-white disabled:opacity-50">{versionLoading ? "Saving..." : editingVersionId ? "Update draft" : "Save named version"}</button>
                </div>
              )}

              {editingVersionId && (
                <p className="mt-6 rounded-xl border border-brand-200 bg-brand-50 p-4 text-sm text-brand-900">
                  Editing draft #{editingVersionId}. Saving updates this draft; approved versions stay immutable.
                </p>
              )}
              <section id="resume-versions" className="mt-8 scroll-mt-24">
                <h3 className="text-lg font-semibold text-ink-950">Saved versions</h3>
                {versions.length === 0 && <p className="mt-2 text-sm text-ink-600">No saved versions for this resume yet.</p>}
                <ul className="mt-3 space-y-3">
                  {versions.map((version) => (
                    <li key={version.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-ink-200 p-4">
                      <div><p className="font-semibold text-ink-900">{version.variant_name} · v{version.version_number}</p><p className="text-sm text-ink-600">{version.job_title} · {version.approval_status}</p><p className="text-xs text-ink-500">{version.content?.template_metadata?.name || "Classic Professional"}</p></div>
                      <button type="button" onClick={() => reviewSavedVersion(version.id)} className="rounded-lg border border-ink-300 px-3 py-2 text-sm font-medium">Preview saved version {version.version_number}</button>
                      {version.approval_status === "draft"
                        ? (
                          <div className="flex flex-wrap gap-2">
                            <button type="button" onClick={() => handleEdit(version)} className="rounded-lg border border-ink-300 px-3 py-2 text-sm font-medium">Edit draft</button>
                            <button type="button" onClick={() => handleApprove(version.id)} className="rounded-lg border border-ink-300 px-3 py-2 text-sm font-medium">Candidate approve</button>
                            <button type="button" onClick={() => handleDelete(version.id)} className="rounded-lg border border-red-300 px-3 py-2 text-sm font-medium text-red-700">Delete draft</button>
                          </div>
                        )
                        : <div className="flex gap-2"><button type="button" onClick={() => handleExport(version.id, "docx")} className="rounded-lg border border-ink-300 px-3 py-2 text-sm font-medium">Export DOCX</button><button type="button" onClick={() => handleExport(version.id, "pdf")} className="rounded-lg border border-ink-300 px-3 py-2 text-sm font-medium">Export PDF</button></div>}
                    </li>
                  ))}
                </ul>
                {savedPdf && <div className="mt-5"><p className="mb-2 text-sm">Saved version #{savedPreviewId}</p><ResumeDocumentPreview preview={savedPdf} loading={false} error="" onRefresh={() => reviewSavedVersion(savedPreviewId)} /></div>}
              </section>
            </section>
          )}
        </section>
      </div>
    </main>
  )
}

export default ResumeAILab
