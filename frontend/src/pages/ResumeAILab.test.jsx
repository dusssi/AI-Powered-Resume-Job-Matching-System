import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import ResumeAILab from "./ResumeAILab"
import * as api from "../services/api"

vi.mock("../services/api", () => ({
  getMyResumes: vi.fn(),
  getResumeEvidence: vi.fn(),
  listResumeVersions: vi.fn(),
  previewResumeDraft: vi.fn(),
  saveResumeVersion: vi.fn(),
  approveResumeVersion: vi.fn(),
  downloadResumeVersion: vi.fn(),
  submitCandidateApplication: vi.fn(),
  getResumeExportQuality: vi.fn(),
}))

const draft = {
  sections: [{
    heading: "Skills",
    items: [{
      text: "Python",
      evidence: [{
        source_type: "source_resume",
        source_id: 1,
        field: "skills",
        excerpt: "Python",
      }],
    }],
  }],
  analysis: { overall_score: 75, dimensions: {} },
  unsupported_claims: [],
  review_claims: [],
}

const savedVersion = {
  id: 10,
  version_number: 1,
  variant_name: "Backend Engineer",
  approval_status: "draft",
  review_confirmed: false,
  job_posting_id: 42,
  created_at: "2026-11-08T10:00:00Z",
  content: { sections: draft.sections, review_count: 0, unsupported_count: 0 },
  analysis: { optimized: { overall_score: 80 } },
}

function renderLab(initialEntry = "/resume-lab?resume_id=1&job_posting_id=42") {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route path="/resume-lab" element={<ResumeAILab />} />
      </Routes>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  vi.clearAllMocks()
  api.getMyResumes.mockResolvedValue({ resumes: [{ resume_id: 1, filename: "resume.pdf" }] })
  api.getResumeEvidence.mockResolvedValue({ resume_id: 1, review_status: { unreviewed_facts: 0, unresolved_conflicts: 0 } })
  api.listResumeVersions.mockResolvedValue([])
  api.previewResumeDraft.mockResolvedValue(draft)
  api.saveResumeVersion.mockResolvedValue(savedVersion)
  api.getResumeExportQuality.mockResolvedValue({
    version_id: 10,
    version_number: 1,
    export_format: "pdf",
    validation: { valid: true, word_coverage: 1 },
    layout: { layout_check: "pdf_text_geometry", page_count: 1 },
    visual_render: { rendered: true, rendered_page_count: 1 },
    disclaimer: "Automated checks do not replace human review.",
  })
})

describe("Resume AI Lab", () => {
  it("normalizes the backend resume-list response and auto-selects the latest source", async () => {
    api.getMyResumes.mockResolvedValue({
      user_id: 7,
      results_count: 1,
      resumes: [{ resume_id: 7, filename: "latest-resume.pdf", skills: ["Python"] }],
    })
    renderLab("/resume-lab")

    const source = await screen.findByLabelText("Source resume")
    await waitFor(() => expect(source.value).toBe("7"))
    expect(screen.getByRole("option", { name: "latest-resume.pdf" })).toBeTruthy()
    expect(api.listResumeVersions).toHaveBeenCalledWith(7)
    expect(api.getResumeEvidence).toHaveBeenCalledWith(7)
  })

  it("shows source evidence, saves a named immutable version and reviews export quality", async () => {
    renderLab()

    expect(await screen.findByText("resume.pdf")).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Analyze and generate draft" }))
    expect(await screen.findByRole("heading", { name: "ATS-style comparison" })).toBeTruthy()

    fireEvent.click(screen.getByText("View source evidence (1)"))
    expect(screen.getByText("Python", { selector: "p" })).toBeTruthy()

    fireEvent.change(screen.getByLabelText("Variant name"), {
      target: { value: "Backend Engineer" },
    })
    fireEvent.click(screen.getByRole("button", { name: "Save new version" }))

    await waitFor(() => expect(api.saveResumeVersion).toHaveBeenCalledWith(
      expect.objectContaining({
        source_resume_id: 1,
        job_posting_id: 42,
        variant_name: "Backend Engineer",
      }),
    ))
    expect(await screen.findByText("v1 · Backend Engineer", { selector: "p" })).toBeTruthy()
    expect(screen.getByRole("option", { name: "v1 · Backend Engineer" })).toBeTruthy()

    fireEvent.click(screen.getByRole("button", { name: "Review PDF" }))
    expect(await screen.findByText(/Export quality report · PDF · version 1/)).toBeTruthy()
    expect(screen.getByText(/Human review required/)).toBeTruthy()
  })

  it("loads an immutable version into the editor without mutating the saved record", async () => {
    api.listResumeVersions.mockResolvedValue([savedVersion])
    renderLab()

    expect(await screen.findByText("v1 · Backend Engineer")).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Load version" }))
    expect(await screen.findByText(/Saving edits will create a new immutable version/)).toBeTruthy()
    expect(screen.getByRole("textbox", { name: "Skills item 1" }).value).toBe("Python")
  })

  it("keeps version-history failures distinct and retries the owner-scoped request", async () => {
    api.listResumeVersions
      .mockRejectedValueOnce(new Error("History unavailable"))
      .mockResolvedValueOnce([savedVersion])
    renderLab()

    expect((await screen.findByRole("alert")).textContent).toContain("History unavailable")
    fireEvent.click(screen.getByRole("button", { name: "Retry version history" }))

    expect(await screen.findByText("v1 · Backend Engineer")).toBeTruthy()
    expect(api.listResumeVersions).toHaveBeenCalledTimes(2)
    expect(api.listResumeVersions).toHaveBeenLastCalledWith(1)
  })

  it("supports role-only drafts and labels role guidance as unverified", async () => {
    api.previewResumeDraft.mockResolvedValueOnce({
      ...draft,
      target_mode: "role",
      target_role: "Data Analyst",
      manual_review_required: true,
      role_suggestions: [{ verified: false, text: "Only add supported source facts." }],
    })
    api.saveResumeVersion.mockResolvedValueOnce({
      ...savedVersion,
      job_posting_id: null,
      external_job_id: null,
      target_mode: "role",
      target_role: "Data Analyst",
      job_title: "Data Analyst",
      job_description: "",
    })
    renderLab("/resume-lab?resume_id=1")

    await screen.findByText("resume.pdf")
    expect(screen.getByText(/deterministic template grounded in your resume and profile evidence/)).toBeTruthy()
    fireEvent.change(screen.getByRole("textbox", { name: "Target role or domain" }), {
      target: { value: "Data Analyst" },
    })
    fireEvent.click(screen.getByRole("button", { name: "Analyze and generate draft" }))

    expect(await screen.findByText(/Role-based draft requires manual review/)).toBeTruthy()
    expect(screen.getByText(/Unverified suggestion: Only add supported source facts/)).toBeTruthy()
    expect(api.previewResumeDraft).toHaveBeenCalledWith({
      source_resume_id: 1,
      target_mode: "role",
      target_role: "Data Analyst",
    })

    fireEvent.click(screen.getByRole("button", { name: "Save new version" }))
    await waitFor(() => expect(api.saveResumeVersion).toHaveBeenCalledWith(expect.objectContaining({
      source_resume_id: 1,
      target_mode: "role",
      target_role: "Data Analyst",
    })))
    expect(screen.queryByRole("button", { name: "Apply with approved version" })).toBeNull()
  })

  it("supports bounded pasted job descriptions as a separate target mode", async () => {
    renderLab("/resume-lab?resume_id=1")

    await screen.findByText("resume.pdf")
    fireEvent.change(screen.getByRole("combobox", { name: "Draft target" }), {
      target: { value: "description" },
    })
    fireEvent.change(screen.getByRole("textbox", { name: "Target role or domain" }), {
      target: { value: "Backend Engineer" },
    })
    const description = "Required: Python and PostgreSQL. Build and maintain backend services safely."
    fireEvent.change(screen.getByRole("textbox", { name: "Job description" }), {
      target: { value: description },
    })
    fireEvent.click(screen.getByRole("button", { name: "Analyze and generate draft" }))

    await waitFor(() => expect(api.previewResumeDraft).toHaveBeenCalledWith({
      source_resume_id: 1,
      target_mode: "description",
      target_role: "Backend Engineer",
      job_description: description,
    }))
  })
})
