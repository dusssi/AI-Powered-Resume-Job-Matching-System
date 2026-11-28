import { DEFAULT_DESIGN } from "../utils/resumeTemplates"
import { readFileSync } from "node:fs"
import { fileURLToPath } from "node:url"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"
import ResumeAILab from "./ResumeAILab"
import {
  analyzeResumeRequirements,
  approveResumeVersion,
  deleteResumeVersion,
  generateOptimizedResume,
  getAvailableJobDetails,
  getMyResumes,
  getResumeReview,
  listResumeVersions,
  previewResumeDraft,
  previewResumePdf,
  saveResumeVersion,
  updateResumeVersion,
} from "../services/api"

vi.mock("../services/api", () => ({
  analyzeResumeRequirements: vi.fn(),
  getMyResumes: vi.fn(),
  getJobDetails: vi.fn(),
  getAvailableJobDetails: vi.fn(),
  getResumeReview: vi.fn(),
  listResumeVersions: vi.fn(),
  previewResumeDraft: vi.fn(),
  previewResumePdf: vi.fn(),
  generateOptimizedResume: vi.fn(),
  previewVersionPdf: vi.fn(),
  saveResumeVersion: vi.fn(),
  updateResumeVersion: vi.fn(),
  deleteResumeVersion: vi.fn(),
  approveResumeVersion: vi.fn(),
  downloadResumeVersion: vi.fn(),
}))

const PDF_RENDER = {
  blob: new Blob(["%PDF-1.7"], { type: "application/pdf" }),
  sha256: "a".repeat(64),
  pages: 1,
  tier: 1,
  adjustments: [],
  summarySource: "deterministic",
}
const REQUIREMENTS_RESULT = {
  original_coverage: { percent: 20, matched: 1, total: 5 },
  current_coverage: { percent: 60, matched: 3, total: 5 },
  requirements: [],
  semantic_status: "unavailable",
  semantic_requirements: [],
  methodology: "Unique supported job terms only.",
}

beforeEach(() => {
  vi.resetAllMocks()
  window.history.replaceState({}, "", "/resume-ai")
  getMyResumes.mockResolvedValue({
    resumes: [{ resume_id: 12, filename: "candidate.docx" }],
  })
  getResumeReview.mockResolvedValue({
    resume_id: 12,
    filename: "candidate.docx",
    extracted_text: "Original candidate source.",
    skills: ["Python"],
    is_generated: false,
  })
  listResumeVersions.mockResolvedValue([])
  previewResumePdf.mockResolvedValue(PDF_RENDER)
  analyzeResumeRequirements.mockResolvedValue(REQUIREMENTS_RESULT)
  globalThis.URL.createObjectURL = vi.fn(() => "blob:resume-preview")
  globalThis.URL.revokeObjectURL = vi.fn()
})

function renderLab() {
  return render(
    <MemoryRouter>
      <ResumeAILab />
    </MemoryRouter>,
  )
}

async function openDraft() {
  fireEvent.change(await screen.findByLabelText("Job description"), {
    target: { value: "Required Python APIs for a backend engineering role." },
  })
  fireEvent.click(screen.getByRole("button", { name: "Preview draft" }))
}

const DRAFT = {
  header: { name: "Synthetic Candidate", contact_lines: ["candidate@example.test"] },
  source_filename: "candidate.docx",
  factual_warning: "Verify all claims.",
  analysis: { overall_score: 72 },
  needs_input: [],
  summary: {
    status: "grounded",
    source: "deterministic",
    text: "Backend engineer focused on Python.",
    disclosure: "Generated deterministically from your profile and source resume, not by AI.",
  },
  sections: [{
    heading: "Experience",
    items: [{
      text: "Built Python APIs.",
      evidence: [{ excerpt: "Built Python APIs." }],
    }],
  }],
}

describe("Resume AI Lab", () => {
  it("loads the full recruiter job description and links back to application review", async () => {
    window.history.replaceState({}, "", "/resume-ai?job_posting_id=17&return_to=%2Fapplications")
    getAvailableJobDetails.mockResolvedValue({
      id: 17,
      title: "Platform Engineer",
      description: "Python, PostgreSQL and API experience required for this role.",
    })
    renderLab()

    expect(await screen.findByDisplayValue(
      "Python, PostgreSQL and API experience required for this role.",
    )).toBeTruthy()
    fireEvent.change(screen.getByLabelText("Draft source"), {
      target: { value: "target_role" },
    })
    expect(screen.getByLabelText("Target role").value).toBe("Platform Engineer")
    expect(screen.getByRole("link", { name: "Return to application review" }).getAttribute("href"))
      .toBe("/applications")
    expect(getAvailableJobDetails).toHaveBeenCalledWith("17")
  })

  it("provides five linked workflow stages with live progress", async () => {
    previewResumeDraft.mockResolvedValue(DRAFT)
    renderLab()
    await screen.findByRole("link", { name: /1\. Source resume/ })
    await openDraft()
    await screen.findByTitle("Resume PDF preview")

    const workflow = screen.getByRole("navigation", { name: "Resume building workflow" })
    const links = workflow.querySelectorAll("a[href]")
    expect([...links].map(link => link.getAttribute("href"))).toEqual([
      "#resume-source",
      "#resume-analysis",
      "#resume-generator",
      "#resume-studio",
      "#resume-versions",
    ])
    expect(screen.getByRole("link", { name: /5\. Approve & export/ }).getAttribute("aria-current")).toBe("step")
  })

  it("uses only explicitly confirmed extracted contacts in the next draft", async () => {
    previewResumeDraft.mockResolvedValue(DRAFT)
    getResumeReview.mockResolvedValue({
      resume_id: 12,
      filename: "candidate.docx",
      extracted_text: "Original candidate source.",
      skills: ["Python"],
      is_generated: false,
      extraction: { sections: [], emails: ["source@example.test"] },
    })
    renderLab()
    fireEvent.click(await screen.findByText("Review and correct extracted fields"))
    fireEvent.change(screen.getByLabelText("Extracted contact detail 1"), {
      target: { value: "confirmed@example.test" },
    })
    fireEvent.click(screen.getByLabelText("I confirm these contact details are accurate and want them in my next draft."))
    fireEvent.click(screen.getByText("Use confirmed facts"))
    await openDraft()

    await waitFor(() => expect(previewResumePdf).toHaveBeenLastCalledWith(expect.objectContaining({
      header: { name: "Synthetic Candidate", contact_lines: ["confirmed@example.test"] },
    })))

    fireEvent.change(within(screen.getByRole("region", { name: "Resume Studio" })).getByLabelText("Contact detail 1"), {
      target: { value: "studio-edited@example.test" },
    })
    fireEvent.click(screen.getByRole("button", { name: "Preview draft" }))
    await waitFor(() => expect(previewResumePdf).toHaveBeenLastCalledWith(expect.objectContaining({
      header: { name: "Synthetic Candidate", contact_lines: ["studio-edited@example.test"] },
    })))
  })

  it("invalidates PDF after editing and refreshes with the current text", async () => {
    previewResumeDraft.mockResolvedValue(DRAFT)
    renderLab()
    await openDraft()
    await screen.findByTitle("Resume PDF preview")
    fireEvent.change(screen.getByLabelText("Experience draft item 1"), { target: { value: "Edited evidence" } })
    expect(screen.queryByTitle("Resume PDF preview")).toBeNull()
    expect(screen.getByRole("region", { name: "Live draft text preview" }).textContent).toContain("Edited evidence")
    fireEvent.click(screen.getByRole("button", { name: "Refresh preview" }))
    await waitFor(() => expect(previewResumePdf).toHaveBeenLastCalledWith(expect.objectContaining({
      sections: [{ heading: "Experience", items: [{ text: "Edited evidence" }] }],
    })))
  })
  it("no longer ships a browser layout engine and embeds the server PDF instead", () => {
    const css = readFileSync(
      fileURLToPath(import.meta.url).replace(/\.test\.jsx$/, ".css"),
      "utf8",
    )
    expect(css).not.toMatch(/\.resume-a4-page\b/)
    expect(css).not.toMatch(/\.resume-page-shell\b/)
    expect(css).toMatch(/\.resume-pdf-frame\s*\{[^}]*height:\s*min\(78vh/s)
    expect(css).toMatch(/\.resume-pdf-frame\s*\{[^}]*min-height:\s*min\(320px/s)
    expect(css).toMatch(/\.resume-preview-controls button,[\s\S]*?\{[^}]*min-height:\s*2\.75rem;/)
  })

  it("renders the draft through the server PDF endpoint with parity metadata", async () => {
    previewResumeDraft.mockResolvedValue(DRAFT)
    renderLab()

    await openDraft()

    expect(await screen.findByText("Verify all claims.")).toBeTruthy()
    expect(previewResumeDraft).toHaveBeenCalledWith({
      sourceResumeId: "12",
      jobDescription: "Required Python APIs for a backend engineering role.",
      inputMode: "source_resume",
      targetRole: "",
      targetDomain: "",
    })

    await waitFor(() => expect(previewResumePdf).toHaveBeenCalledWith({
      templateId: "modern_professional", design: DEFAULT_DESIGN,
      sourceResumeId: "12",
      header: DRAFT.header,
      jobDescription: "Required Python APIs for a backend engineering role.",
      inputMode: "source_resume",
      targetRole: "",
      targetDomain: "",
      sections: [{ heading: "Experience", items: [{ text: "Built Python APIs." }] }],
    }))
    expect(await screen.findByTestId("resume-pdf-meta")).toBeTruthy()
    expect(screen.getByTestId("resume-pdf-meta").textContent).toContain("Page 1 of 1")
    expect(screen.getByTestId("resume-pdf-meta").textContent).toContain("SHA-256 aaaaaaaaaaaa")
    expect(screen.getByTitle("Resume PDF preview").getAttribute("src")).toBe("blob:resume-preview")
    expect(screen.getByRole("link", { name: "Download preview PDF" })).toBeTruthy()
    expect(screen.getByText(/generated deterministically \(not AI\)/)).toBeTruthy()
    expect(screen.queryByRole("button", { name: "Next page" })).toBeNull()
  })

  it("applies reviewed generation through server validation and refreshes summary, ATS and PDF", async () => {
    previewResumeDraft.mockResolvedValue({
      ...DRAFT,
      needs_input: [{
        section: "PROFESSIONAL SUMMARY",
        reason: "Outdated summary warning.",
      }],
      summary: { status: "needs_input", text: "", missing: ["professional summary"] },
    })
    generateOptimizedResume.mockResolvedValue({
      sections: [{
        heading: "Professional Summary",
        items: [{
          text: "Python backend engineer delivering REST APIs.",
          original: "Built Python APIs.",
          evidence: [{ text: "Built Python APIs." }],
          requires_confirmation: true,
        }],
      }, {
        heading: "Experience",
        items: [{
          text: "Built Python APIs.",
          original: "Built Python APIs.",
          evidence: [{ text: "Built Python APIs." }],
          requires_confirmation: false,
          generation_status: "original_preserved",
        }],
      }],
      excluded: [],
      header: { name: "Synthetic Candidate" },
    })
    renderLab()

    await openDraft()
    await screen.findByText(/Professional summary: needs more profile information before export/)
    fireEvent.click(screen.getByRole("button", { name: "Generate AI-Optimized Resume" }))
    await waitFor(() => expect(generateOptimizedResume).toHaveBeenCalled())
    expect(await screen.findByText("Pending factual confirmations: 1")).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Confirm these 1 selected factual rewrite" }))
    fireEvent.click(screen.getByRole("button", { name: "Apply reviewed changes" }))

    expect(await screen.findByText(/Professional summary: AI-generated and reviewed by you/)).toBeTruthy()
    expect(screen.queryByText(/Outdated summary warning/)).toBeNull()
    expect(screen.getByRole("region", { name: "Live draft text preview" }).textContent)
      .toContain("Python backend engineer delivering REST APIs.")
    expect(screen.getByRole("region", { name: "Resume Studio" })).toBeTruthy()
    expect(await screen.findByText(/Current visible supported coverage: 60%/)).toBeTruthy()
    expect(screen.getByLabelText("Resume quality guidance").textContent)
      .toContain("Current visible supported job-term coverage: 60%")
    expect(analyzeResumeRequirements).toHaveBeenLastCalledWith(expect.objectContaining({
      sourceResumeId: "12",
      confirmedFacts: [expect.objectContaining({
        text: "Python backend engineer delivering REST APIs.",
        origin: "ai_review",
      })],
      sections: [{
        heading: "Professional Summary",
        items: [{ text: "Python backend engineer delivering REST APIs." }],
      }, {
        heading: "Experience",
        items: [{ text: "Built Python APIs." }],
      }],
    }))
    await waitFor(() => expect(previewResumePdf).toHaveBeenLastCalledWith(expect.objectContaining({
      sections: [
        {
          heading: "Professional Summary",
          items: [{ text: "Python backend engineer delivering REST APIs." }],
        },
        {
          heading: "Experience",
          items: [{ text: "Built Python APIs." }],
        },
      ],
    })), { timeout: 4000 })

    fireEvent.click(screen.getByRole("button", { name: "Undo edit" }))
    expect(screen.getByText(/Professional summary: needs more profile information before export/)).toBeTruthy()
    expect(screen.getByText(/Outdated summary warning/)).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Redo edit" }))
    expect(screen.getByText(/Professional summary: AI-generated and reviewed by you/)).toBeTruthy()
  })

  it("keeps the existing draft unchanged and explains server validation failures", async () => {
    previewResumeDraft.mockResolvedValue(DRAFT)
    generateOptimizedResume.mockResolvedValue({
      sections: [{
        heading: "Professional Summary",
        items: [{
          text: "Python backend engineer delivering REST APIs.",
          original: "Built Python APIs.",
          evidence: [{ text: "Built Python APIs." }],
          requires_confirmation: true,
        }],
      }],
      excluded: [],
      header: { name: "Synthetic Candidate" },
    })
    analyzeResumeRequirements.mockRejectedValue(new Error("Unsupported claim."))
    renderLab()

    await openDraft()
    await screen.findByText(/Professional summary: generated deterministically \(not AI\)/)
    fireEvent.click(screen.getByRole("button", { name: "Generate AI-Optimized Resume" }))
    await screen.findByText("Pending factual confirmations: 1")
    fireEvent.click(screen.getByLabelText(/I confirm every claim/))
    fireEvent.click(screen.getByRole("button", { name: "Apply reviewed changes" }))

    expect((await screen.findByRole("alert")).textContent).toContain(
      "The server could not validate the reviewed claims, so nothing was applied. Unsupported claim.",
    )
    expect(screen.getByRole("region", { name: "Live draft text preview" }).textContent)
      .toContain("Built Python APIs.")
    expect(screen.getByRole("region", { name: "Live draft text preview" }).textContent)
      .not.toContain("Python backend engineer delivering REST APIs.")
    expect(screen.getByText(/Professional summary: generated deterministically \(not AI\)/)).toBeTruthy()
    expect(screen.getByLabelText("Generated Professional Summary proposal 1")).toBeTruthy()
  })

  it("does not apply a proposal when the draft changes during server validation", async () => {
    let finishValidation
    analyzeResumeRequirements.mockImplementation(() => new Promise(resolve => {
      finishValidation = resolve
    }))
    previewResumeDraft.mockResolvedValue(DRAFT)
    generateOptimizedResume.mockResolvedValue({
      sections: [{
        heading: "Professional Summary",
        items: [{
          text: "Python backend engineer delivering REST APIs.",
          original: "Built Python APIs.",
          evidence: [{ text: "Built Python APIs." }],
          requires_confirmation: true,
        }],
      }],
      excluded: [],
      header: { name: "Synthetic Candidate" },
    })
    renderLab()

    await openDraft()
    await screen.findByText(/Professional summary: generated deterministically \(not AI\)/)
    fireEvent.click(screen.getByRole("button", { name: "Generate AI-Optimized Resume" }))
    await screen.findByText("Pending factual confirmations: 1")
    fireEvent.click(screen.getByLabelText(/I confirm every claim/))
    fireEvent.click(screen.getByRole("button", { name: "Apply reviewed changes" }))
    await waitFor(() => expect(analyzeResumeRequirements).toHaveBeenCalled())

    fireEvent.change(screen.getByLabelText("Experience draft item 1"), {
      target: { value: "Edited while validation was running." },
    })
    finishValidation(REQUIREMENTS_RESULT)

    expect(await screen.findByText(/The draft changed while the claims were being validated/)).toBeTruthy()
    expect(screen.getByRole("region", { name: "Live draft text preview" }).textContent)
      .toContain("Edited while validation was running.")
    expect(screen.getByRole("region", { name: "Live draft text preview" }).textContent)
      .not.toContain("Python backend engineer delivering REST APIs.")
  })

  it("discloses fit adjustments instead of silently shrinking the page", async () => {
    previewResumeDraft.mockResolvedValue(DRAFT)
    previewResumePdf.mockResolvedValue({
      ...PDF_RENDER,
      tier: 4,
      adjustments: [
        { section: "PROJECTS", index: 3, reason: "omitted_low_relevance" },
        { section: "PROFESSIONAL SUMMARY", index: 0, reason: "summary_trimmed_to_line_limit" },
      ],
    })
    renderLab()

    await openDraft()

    expect(await screen.findByText("Fit adjustments applied to keep one page")).toBeTruthy()
    expect(screen.getByText(/PROJECTS: a low-priority item was omitted/)).toBeTruthy()
    expect(screen.getByText(/PROFESSIONAL SUMMARY: the summary was capped at three lines/)).toBeTruthy()
  })

  it("surfaces needs-input as a blocking alert", async () => {
    previewResumeDraft.mockResolvedValue({
      ...DRAFT,
      needs_input: [{
        section: "PROFESSIONAL SUMMARY",
        field: "summary",
        reason: "A verified professional summary could not be generated.",
      }],
      summary: { status: "needs_input", text: "", missing: ["headline or degree"] },
    })
    previewResumePdf.mockResolvedValue({ ...PDF_RENDER, adjustments: [] })
    renderLab()

    await openDraft()

    expect(await screen.findByText(/PROFESSIONAL SUMMARY: A verified professional summary/)).toBeTruthy()
    expect(screen.getByText(/needs more profile information before export/)).toBeTruthy()
  })

  it("reports PDF rendering failures without losing the draft", async () => {
    previewResumeDraft.mockResolvedValue(DRAFT)
    previewResumePdf.mockRejectedValue(new Error("PDF export must be exactly one page."))
    renderLab()

    await openDraft()

    expect(await screen.findByText("PDF export must be exactly one page.")).toBeTruthy()
    expect(screen.getByLabelText("Experience draft item 1").value).toBe("Built Python APIs.")
  })

  it("saves, approves, and offers exports for a source-grounded version", async () => {
    previewResumeDraft.mockResolvedValue(DRAFT)
    saveResumeVersion.mockResolvedValue({ id: 5 })
    listResumeVersions
      .mockResolvedValueOnce([])
      .mockResolvedValueOnce([{
        id: 5,
        version_number: 1,
        variant_name: "Backend role",
        job_title: "Pasted job description",
        approval_status: "draft",
      }])
      .mockResolvedValueOnce([{
        id: 5,
        version_number: 1,
        variant_name: "Backend role",
        job_title: "Pasted job description",
        approval_status: "approved",
      }])
    approveResumeVersion.mockResolvedValue({ id: 5, approval_status: "approved" })
    renderLab()

    await openDraft()
    expect(await screen.findByRole("button", { name: "Save named version" })).toBeTruthy()

    fireEvent.click(screen.getByRole("button", { name: "Save named version" }))
    expect(await screen.findByText("Backend role · v1")).toBeTruthy()
    expect(saveResumeVersion).toHaveBeenCalledWith({
      sourceResumeId: "12",
      jobDescription: "Required Python APIs for a backend engineering role.",
      inputMode: "source_resume",
      targetRole: "",
      targetDomain: "",
      variantName: "Tailored draft",
      templateId: "modern_professional",
      design: DEFAULT_DESIGN,
      header: DRAFT.header,
      sections: [{ heading: "Experience", items: [{ text: "Built Python APIs." }] }],
    })

    const confirmation = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true)
    fireEvent.click(screen.getByRole("button", { name: "Candidate approve" }))
    expect(approveResumeVersion).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole("button", { name: "Candidate approve" }))
    confirmation.mockRestore()
    expect(await screen.findByRole("button", { name: "Export DOCX" })).toBeTruthy()
    expect(approveResumeVersion).toHaveBeenCalledWith(5, true)
  })

  it("sends edited structured header details to PDF preview and saved draft", async () => {
    previewResumeDraft.mockResolvedValue(DRAFT)
    saveResumeVersion.mockResolvedValue({ id: 8 })
    listResumeVersions.mockResolvedValueOnce([]).mockResolvedValueOnce([])
    renderLab()
    await openDraft()

    fireEvent.change(await screen.findByLabelText("Resume name"), {
      target: { value: "Updated Candidate" },
    })
    fireEvent.change(screen.getByLabelText("Contact detail 1"), {
      target: { value: "updated@example.test" },
    })
    fireEvent.click(screen.getByRole("button", { name: "Refresh preview" }))
    await waitFor(() => expect(previewResumePdf).toHaveBeenLastCalledWith(expect.objectContaining({
      header: { name: "Updated Candidate", contact_lines: ["updated@example.test"] },
    })))

    fireEvent.click(screen.getByRole("button", { name: "Save named version" }))
    await waitFor(() => expect(saveResumeVersion).toHaveBeenCalledWith(expect.objectContaining({
      header: { name: "Updated Candidate", contact_lines: ["updated@example.test"] },
    })))
  })

  it("supports the target-role mode and persists the target with the version", async () => {
    previewResumeDraft.mockResolvedValue(DRAFT)
    saveResumeVersion.mockResolvedValue({ id: 6 })
    listResumeVersions.mockResolvedValueOnce([]).mockResolvedValueOnce([{
      id: 6,
      version_number: 1,
      variant_name: "Target draft",
      job_title: "Data Platform Engineer",
      approval_status: "draft",
    }])
    renderLab()

    fireEvent.change(await screen.findByLabelText("Draft source"), {
      target: { value: "target_role" },
    })
    fireEvent.change(screen.getByLabelText("Target role"), {
      target: { value: "Data Platform Engineer" },
    })
    fireEvent.click(screen.getByRole("button", { name: "Preview draft" }))

    await waitFor(() => expect(previewResumeDraft).toHaveBeenCalledWith({
      sourceResumeId: "12",
      jobDescription: "",
      inputMode: "target_role",
      targetRole: "Data Platform Engineer",
      targetDomain: "",
    }))
    expect(await screen.findByRole("button", { name: "Save named version" })).toBeTruthy()

    fireEvent.click(screen.getByRole("button", { name: "Save named version" }))
    expect(await screen.findByText("Target draft · v1")).toBeTruthy()
    expect(saveResumeVersion).toHaveBeenCalledWith(expect.objectContaining({
      inputMode: "target_role",
      targetRole: "Data Platform Engineer",
    }))
  })

  it("disables draft creation when the mode inputs are incomplete", async () => {
    renderLab()
    const button = await screen.findByRole("button", { name: "Preview draft" })
    expect(button.disabled).toBe(true)
    fireEvent.change(screen.getByLabelText("Draft source"), {
      target: { value: "target_role" },
    })
    expect(screen.getByRole("button", { name: "Preview draft" }).disabled).toBe(true)
    fireEvent.change(screen.getByLabelText("Target role"), {
      target: { value: "Backend Engineer" },
    })
    expect(screen.getByRole("button", { name: "Preview draft" }).disabled).toBe(false)
  })

  it("edits and deletes drafts but never approved versions", async () => {
    const draftVersion = {
      id: 11,
      version_number: 1,
      variant_name: "Editable draft",
      job_title: "Backend role",
      approval_status: "draft",
      content: {
        sections: [{
          heading: "Experience",
          items: [{ text: "Built Python APIs.", support_status: "source_match", evidence: [{ excerpt: "Built Python APIs." }] }],
        }],
      },
    }
    listResumeVersions
      .mockResolvedValueOnce([draftVersion])
      .mockResolvedValueOnce([draftVersion])
      .mockResolvedValueOnce([])
    updateResumeVersion.mockResolvedValue({ id: 11 })
    deleteResumeVersion.mockResolvedValue(undefined)
    renderLab()

    fireEvent.click(await screen.findByRole("button", { name: "Edit draft" }))
    expect(screen.getByText(/Editing draft #11/)).toBeTruthy()
    expect(screen.getByLabelText("Experience draft item 1").value).toBe("Built Python APIs.")
    fireEvent.click(screen.getByRole("button", { name: "Update draft" }))
    await waitFor(() => expect(updateResumeVersion).toHaveBeenCalledWith(11, expect.objectContaining({
      variantName: "Editable draft",
    })))
    expect(saveResumeVersion).not.toHaveBeenCalled()

    fireEvent.click(await screen.findByRole("button", { name: "Delete draft" }))
    await waitFor(() => expect(deleteResumeVersion).toHaveBeenCalledWith(11))
  })

  it("displays legacy saved versions with the Classic Professional default", async () => {
    listResumeVersions.mockResolvedValueOnce([{
      id: 8,
      version_number: 1,
      variant_name: "Earlier version",
      job_title: "Backend role",
      approval_status: "draft",
      content: { sections: [] },
    }])
    renderLab()

    expect(await screen.findByText("Earlier version · v1")).toBeTruthy()
    expect(screen.getByText("Classic Professional", { selector: "p" })).toBeTruthy()
    expect(screen.queryByLabelText("Resume template")).toBeNull()
  })
})
