import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import ResumeAILab from "./ResumeAILab"
import * as api from "../services/api"

vi.mock("../services/api", () => ({
  getMyResumes: vi.fn(),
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

function renderLab() {
  return render(
    <MemoryRouter initialEntries={["/resume-lab?resume_id=1&job_posting_id=42"]}>
      <Routes>
        <Route path="/resume-lab" element={<ResumeAILab />} />
      </Routes>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  vi.clearAllMocks()
  api.getMyResumes.mockResolvedValue([{ id: 1, original_filename: "resume.pdf" }])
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
})
