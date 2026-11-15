import { readFileSync } from "node:fs"
import { fileURLToPath } from "node:url"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"
import ResumeAILab from "./ResumeAILab"
import {
  analyzeJobDescription,
  analyzeSkillGap,
  approveResumeVersion,
  deleteResumeVersion,
  getMyResumes,
  getResumeEvidence,
  getResumeReview,
  listResumeVersions,
  previewResumeDraft,
  previewResumePdf,
  restoreResumeVersion,
  saveResumeVersion,
  updateResumeVersion,
} from "../services/api"

vi.mock("../services/api", () => ({
  getMyResumes: vi.fn(),
  getResumeReview: vi.fn(),
  listResumeVersions: vi.fn(),
  previewResumeDraft: vi.fn(),
  previewResumePdf: vi.fn(),
  saveResumeVersion: vi.fn(),
  updateResumeVersion: vi.fn(),
  deleteResumeVersion: vi.fn(),
  approveResumeVersion: vi.fn(),
  downloadResumeVersion: vi.fn(),
  analyzeJobDescription: vi.fn(),
  analyzeSkillGap: vi.fn(),
  getResumeEvidence: vi.fn(),
  restoreResumeVersion: vi.fn(),
}))

const PDF_RENDER = {
  blob: new Blob(["%PDF-1.7"], { type: "application/pdf" }),
  sha256: "a".repeat(64),
  pages: 1,
  tier: 1,
  adjustments: [],
  summarySource: "deterministic",
}

beforeEach(() => {
  vi.resetAllMocks()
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
  globalThis.URL.createObjectURL = vi.fn(() => "blob:resume-preview")
  globalThis.URL.revokeObjectURL = vi.fn()
  analyzeJobDescription.mockResolvedValue({
    title: "Senior Backend Engineer",
    company: "Acme Analytics",
    location: "Bengaluru, India",
    experience_level: "senior",
    min_experience_years: 4,
    required_skills: ["python", "postgresql", "docker"],
    preferred_skills: ["aws"],
    contextual_skills: [],
    responsibilities: ["Build REST APIs in Python using FastAPI"],
    education_requirements: [],
    confidence_notes: ["Skills found outside a requirement-like section were treated as required."],
    editable: true,
    input_mode: "pasted_job_description",
  })
  analyzeSkillGap.mockResolvedValue({
    status: "ok",
    requirement_source: "candidate_reviewed",
    verified_matching: [{
      name: "python",
      requirement_type: "required",
      match_status: "verified",
      priority: "high",
      source: "profile_skill",
      candidate_evidence: [{ source_type: "profile_skill", field: "skills.name", excerpt: "Python", source_label: "Profile skill" }],
      suggested_learning_action: "Keep this evidence current.",
      verification_available: false,
    }],
    missing_required: [{
      name: "docker",
      requirement_type: "required",
      match_status: "missing",
      priority: "high",
      source: null,
      candidate_evidence: [],
      suggested_learning_action: "Build verifiable evidence for docker.",
      verification_available: true,
    }],
    preferred_not_established: [{
      name: "aws",
      requirement_type: "preferred",
      match_status: "preferred_not_established",
      priority: "medium",
      source: null,
      candidate_evidence: [],
      suggested_learning_action: "Optional. Build verifiable evidence for aws.",
      verification_available: true,
    }],
    contextual_skills: [],
    counts: { verified_matching: 1, missing_required: 1, preferred_not_established: 1, contextual: 0, total_job_skills: 4 },
    verification_note: "A parser failing to detect a skill does not prove you lack it.",
    learning_actions_note: "Learning actions reference first-party, official resources only.",
  })
  getResumeEvidence.mockResolvedValue({
    source_resume: { id: 12 },
    resumes: [{ id: 12 }],
    profile: { present: true, completeness: 70 },
    items: [],
    counts: { skills: 3, projects: 1, experience: 1, education: 1, certifications: 1, leadership: 1, languages: 2 },
    missing: [],
    conflicts: [],
    summary_ready: true,
  })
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
      sourceResumeId: "12",
      jobDescription: "Required Python APIs for a backend engineering role.",
      inputMode: "source_resume",
      targetRole: "",
      targetDomain: "",
    }))
    expect(await screen.findByTestId("resume-pdf-meta")).toBeTruthy()
    expect(screen.getByTestId("resume-pdf-meta").textContent).toContain("Page 1 of 1")
    expect(screen.getByTestId("resume-pdf-meta").textContent).toContain("SHA-256 aaaaaaaaaaaa")
    expect(screen.getByTitle("A4 resume PDF preview").getAttribute("src")).toBe("blob:resume-preview")
    expect(screen.getByRole("link", { name: "Download preview PDF" })).toBeTruthy()
    expect(screen.getByText(/generated deterministically \(not AI\)/)).toBeTruthy()
    expect(screen.queryByRole("button", { name: "Next page" })).toBeNull()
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
      templateId: "classic_professional",
      sections: [{ heading: "Experience", items: [{ text: "Built Python APIs." }] }],
    })

    fireEvent.click(screen.getByRole("button", { name: "Candidate approve" }))
    expect(await screen.findByRole("button", { name: "Export DOCX" })).toBeTruthy()
    expect(approveResumeVersion).toHaveBeenCalledWith(5, true)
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

  it("analyses the pasted job description and reports a three-category skill gap", async () => {
    renderLab()

    fireEvent.change(await screen.findByLabelText("Job description"), {
      target: { value: "Required Python APIs, PostgreSQL and Docker for a backend engineering role." },
    })
    fireEvent.click(screen.getByRole("button", { name: "Analyse job description" }))

    expect(await screen.findByText("Senior Backend Engineer")).toBeTruthy()
    expect(screen.getByText("Acme Analytics")).toBeTruthy()
    expect(screen.getByLabelText("Required skills (edit me)").value).toBe("python\npostgresql\ndocker")
    expect(analyzeJobDescription).toHaveBeenCalledWith({
      sourceResumeId: "12",
      jobDescription: "Required Python APIs, PostgreSQL and Docker for a backend engineering role.",
    })

    fireEvent.click(screen.getByRole("button", { name: "Check my evidence against this job" }))
    expect(await screen.findByTestId("skill-gap-report")).toBeTruthy()
    expect(screen.getByText("1 verified · 1 missing required · 1 preferred not established · 0 contextual")).toBeTruthy()
    expect(screen.getByText("docker")).toBeTruthy()
    expect(analyzeSkillGap).toHaveBeenCalledWith(expect.objectContaining({
      requiredSkills: ["python", "postgresql", "docker"],
      preferredSkills: ["aws"],
    }))
  })

  it("shows the evidence inventory only when requested and flags gaps", async () => {
    getResumeEvidence.mockResolvedValueOnce({
      source_resume: { id: 12 },
      resumes: [{ id: 12 }],
      profile: { present: false, completeness: null },
      items: [],
      counts: { skills: 0 },
      missing: [{ section: "PROFILE", detail: "No candidate profile is saved yet." }],
      conflicts: [],
      summary_ready: false,
    })
    renderLab()

    fireEvent.change(await screen.findByLabelText("Job description"), {
      target: { value: "Required Python APIs, PostgreSQL and Docker for a backend engineering role." },
    })
    fireEvent.click(await screen.findByRole("button", { name: "Show evidence inventory" }))

    expect(await screen.findByTestId("evidence-inventory")).toBeTruthy()
    expect(screen.getByText(/No candidate profile is saved yet/)).toBeTruthy()
    expect(getResumeEvidence).toHaveBeenCalledWith({ sourceResumeId: "12" })
  })

  it("restores a saved version as a fresh draft via the backend endpoint", async () => {
    const version = {
      id: 21,
      version_number: 2,
      variant_name: "Backend role",
      job_title: "Backend Engineer",
      approval_status: "approved",
      content: { sections: [] },
    }
    listResumeVersions.mockResolvedValue([version])
    restoreResumeVersion.mockResolvedValue({ id: 22, version_number: 3 })
    renderLab()

    fireEvent.click(await screen.findByRole("button", { name: "Restore as draft" }))
    await waitFor(() => expect(restoreResumeVersion).toHaveBeenCalledWith(21))
    await waitFor(() => expect(listResumeVersions).toHaveBeenCalledTimes(2))
  })

  it("renders item priority and reasoning in the draft editor", async () => {
    previewResumeDraft.mockResolvedValue({
      ...DRAFT,
      dedup_report: [{ section: "WORK EXPERIENCE", text: "Built Python APIs.", kept_in: "EXPERIENCE" }],
      sections: [{
        heading: "WORK EXPERIENCE",
        items: [{
          text: "Built Python APIs.",
          evidence: [{ excerpt: "Built Python APIs." }],
          priority: "high",
          why: "Matches 2 target term(s): api, python",
        }],
      }],
    })
    renderLab()

    await openDraft()

    expect(await screen.findByText(/Matches 2 target term/)).toBeTruthy()
    expect(screen.getByText(/Duplicate lines collapsed \(1\)/)).toBeTruthy()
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
