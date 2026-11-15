import { readFileSync } from "node:fs"
import { fileURLToPath } from "node:url"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"
import ResumeAILab from "./ResumeAILab"
import {
  approveResumeVersion,
  getMyResumes,
  getResumeReview,
  listResumeVersions,
  previewResumeDraft,
  saveResumeVersion,
} from "../services/api"

vi.mock("../services/api", () => ({
  getMyResumes: vi.fn(),
  getResumeReview: vi.fn(),
  listResumeVersions: vi.fn(),
  previewResumeDraft: vi.fn(),
  saveResumeVersion: vi.fn(),
  approveResumeVersion: vi.fn(),
  downloadResumeVersion: vi.fn(),
}))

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
})

function renderLab() {
  return render(
    <MemoryRouter>
      <ResumeAILab />
    </MemoryRouter>,
  )
}

describe("Resume AI Lab", () => {
  it("keeps oversized pages start-aligned and preview controls at least 44px", () => {
    // jsdom cannot calculate flex layout; browser viewport checks complement
    // these assertions on the CSS rules that keep both page edges reachable.
    const previewStyles = readFileSync(fileURLToPath(import.meta.url).replace(/\.test\.jsx$/, ".css"), "utf8")
    expect(previewStyles).toMatch(/\.resume-preview-pages\s*\{[^}]*align-items:\s*flex-start;/s)
    expect(previewStyles).toMatch(/\.resume-page-shell\s*\{[^}]*margin-inline:\s*auto;/s)
    expect(previewStyles).toMatch(/\.resume-preview-controls button,[\s\S]*?\{[^}]*min-width:\s*2\.75rem;[^}]*min-height:\s*2\.75rem;/)
    expect(previewStyles).toMatch(/min-height:\s*min\(320px,\s*70vh\)/)
  })

  it("fits the page to a narrow, short preview without changing manual zoom", async () => {
    previewResumeDraft.mockResolvedValue({
      factual_warning: "Verify all claims.",
      sections: [{ heading: "Experience", items: [{ text: "Built Python APIs." }] }],
    })
    renderLab()
    fireEvent.change(await screen.findByLabelText("Job description"), {
      target: { value: "Required Python APIs for a backend engineering role." },
    })
    fireEvent.click(screen.getByRole("button", { name: "Preview tailored draft" }))
    const viewport = await screen.findByLabelText("A4 resume document")
    vi.spyOn(viewport, "getBoundingClientRect").mockReturnValue({
      width: 246, height: 154, top: 0, right: 246, bottom: 154, left: 0,
      x: 0, y: 0, toJSON: () => ({}),
    })
    fireEvent.click(screen.getByRole("button", { name: "Fit to page" }))
    expect(screen.getByLabelText("Zoom level").textContent).toBe("11%")
    fireEvent.click(screen.getByRole("button", { name: "Reset zoom" }))
    expect(screen.getByLabelText("Zoom level").textContent).toBe("100%")
    fireEvent.click(screen.getByRole("button", { name: "Zoom out" }))
    expect(screen.getByLabelText("Zoom level").textContent).toBe("90%")
  })

  it("loads the candidate's source and clearly labels it read-only", async () => {
    renderLab()

    expect(await screen.findByText("Original candidate source.")).toBeTruthy()
    expect(screen.getByText("Original source · read only")).toBeTruthy()
    expect(screen.getByText("Python")).toBeTruthy()
    expect(getResumeReview).toHaveBeenCalledWith("12")
  })

  it("shows a clear error when source review fails", async () => {
    getResumeReview.mockRejectedValueOnce(new Error("Resume review unavailable"))
    renderLab()

    expect(await screen.findByRole("alert")).toHaveProperty(
      "textContent",
      "Resume review unavailable",
    )
    expect(screen.queryByText("Original source · read only")).toBeNull()
  })

  it("offers upload when the candidate has no resumes", async () => {
    getMyResumes.mockResolvedValueOnce({ resumes: [] })
    renderLab()

    expect(await screen.findByText("Your library is empty")).toBeTruthy()
    expect(screen.getByRole("link", { name: "Upload another resume" })).toBeTruthy()
    await waitFor(() => expect(getResumeReview).not.toHaveBeenCalled())
  })

  it("clears a prior source error after a later request succeeds", async () => {
    getMyResumes.mockResolvedValueOnce({
      resumes: [
        { resume_id: 12, filename: "candidate.docx" },
        { resume_id: 13, filename: "other.pdf" },
      ],
    })
    getResumeReview
      .mockRejectedValueOnce(new Error("Temporary source error"))
      .mockResolvedValueOnce({
        resume_id: 13,
        filename: "other.pdf",
        extracted_text: "Second resume source.",
        skills: [],
        is_generated: false,
      })
      .mockResolvedValueOnce({
        resume_id: 12,
        filename: "candidate.docx",
        extracted_text: "Recovered source.",
        skills: [],
        is_generated: false,
      })
    renderLab()

    expect(await screen.findByText("Temporary source error")).toBeTruthy()
    fireEvent.change(screen.getByLabelText("Resume"), {
      target: { value: "13" },
    })
    expect(await screen.findByText("Second resume source.")).toBeTruthy()
    fireEvent.change(screen.getByLabelText("Resume"), {
      target: { value: "12" },
    })
    expect(await screen.findByText("Recovered source.")).toBeTruthy()
    await waitFor(() => {
      expect(screen.queryByRole("alert")).toBeNull()
    })
  })

  it("previews, edits, saves, approves, and offers exports for a source-grounded version", async () => {
    const draft = {
      source_filename: "candidate.docx",
      factual_warning: "Verify all claims.",
      analysis: { overall_score: 72 },
      sections: [{
        heading: "Experience",
        items: [{
          text: "Built Python APIs.",
          evidence: [{ excerpt: "Built Python APIs." }],
        }],
      }],
    }
    previewResumeDraft.mockResolvedValue(draft)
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

    expect(await screen.findByText("Original candidate source.")).toBeTruthy()
    fireEvent.change(await screen.findByLabelText("Job description"), {
      target: { value: "Required Python APIs for a backend engineering role." },
    })
    fireEvent.click(screen.getByRole("button", { name: "Preview tailored draft" }))
    expect(await screen.findByText("Verify all claims.")).toBeTruthy()
    const resumePage = screen.getByTestId("resume-page-1")
    expect(resumePage.style.width).toBe("210mm")
    expect(resumePage.style.height).toBe("297mm")
    expect(resumePage.dataset.template).toBe("classic_professional")
    expect(screen.getByText("Page 1 of 1", { selector: "span" })).toBeTruthy()
    expect(previewResumeDraft).toHaveBeenCalledWith({
      sourceResumeId: "12",
      jobDescription: "Required Python APIs for a backend engineering role.",
    })

    fireEvent.change(screen.getByLabelText("Experience draft item 1"), {
      target: { value: "Built Python APIs." },
    })
    fireEvent.change(screen.getByLabelText("Resume template"), {
      target: { value: "modern_minimal" },
    })
    expect(resumePage.dataset.template).toBe("modern_minimal")
    expect(saveResumeVersion).not.toHaveBeenCalled()
    fireEvent.change(screen.getByLabelText("Resume template"), {
      target: { value: "tech_developer" },
    })
    expect(resumePage.dataset.template).toBe("tech_developer")
    expect(screen.getByLabelText("Experience draft item 1").value).toBe("Built Python APIs.")
    expect(draft.sections[0].items[0].evidence).toEqual([
      { excerpt: "Built Python APIs." },
    ])
    fireEvent.click(screen.getByRole("button", { name: "Save named version" }))
    expect(await screen.findByText("Backend role · v1")).toBeTruthy()
    expect(saveResumeVersion).toHaveBeenCalledWith({
      sourceResumeId: "12",
      jobDescription: "Required Python APIs for a backend engineering role.",
      variantName: "Tailored draft",
      templateId: "tech_developer",
      sections: [{
        heading: "Experience",
        items: [{ text: "Built Python APIs." }],
      }],
    })

    fireEvent.click(screen.getByRole("button", { name: "Candidate approve" }))
    expect(await screen.findByRole("button", { name: "Export DOCX" })).toBeTruthy()
    expect(approveResumeVersion).toHaveBeenCalledWith(5, true)
  })

  it("paginates long source content and supports page navigation, zoom, reset, and fit", async () => {
    const longItem = Array.from({ length: 80 }, () => "Python").join(" ")
    previewResumeDraft.mockResolvedValue({
      factual_warning: "Verify all claims.",
      sections: [{
        heading: "Experience",
        items: Array.from({ length: 5 }, (_, index) => ({
          text: `Project ${index + 1}: ${longItem}`,
          evidence: [{ excerpt: `Project ${index + 1}: ${longItem}` }],
          support_status: "source_match",
        })),
      }],
    })
    renderLab()

    fireEvent.change(await screen.findByLabelText("Job description"), {
      target: { value: "Required Python APIs for a backend engineering role." },
    })
    fireEvent.click(screen.getByRole("button", { name: "Preview tailored draft" }))

    expect(await screen.findByText("Page 1 of 2", { selector: "span" })).toBeTruthy()
    expect(screen.getByTestId("resume-page-2").dataset.template).toBe("classic_professional")
    fireEvent.click(screen.getByRole("button", { name: "Next page" }))
    expect(screen.getByText("Page 2 of 2", { selector: "span" })).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Previous page" }))
    expect(screen.getByText("Page 1 of 2", { selector: "span" })).toBeTruthy()

    const viewport = screen.getByLabelText("A4 resume document")
    vi.spyOn(viewport, "getBoundingClientRect").mockReturnValue({
      width: 600,
      height: 900,
      top: 0,
      right: 600,
      bottom: 900,
      left: 0,
      x: 0,
      y: 0,
      toJSON: () => ({}),
    })
    fireEvent.click(screen.getByRole("button", { name: "Zoom in" }))
    expect(screen.getByLabelText("Zoom level").textContent).toBe("90%")
    fireEvent.click(screen.getByRole("button", { name: "Fit to page" }))
    expect(screen.getByLabelText("Zoom level").textContent).toBe("72%")
    fireEvent.click(screen.getByRole("button", { name: "Reset zoom" }))
    expect(screen.getByLabelText("Zoom level").textContent).toBe("100%")
    fireEvent.click(screen.getByRole("button", { name: "Zoom out" }))
    expect(screen.getByLabelText("Zoom level").textContent).toBe("90%")
  })

  it("emphasizes only explicit technical skill and project stack categories", async () => {
    previewResumeDraft.mockResolvedValue({
      factual_warning: "Verify all claims.",
      sections: [{
        heading: "Skills",
        items: [{
          text: "Programming Languages: Python, TypeScript",
          evidence: [{ excerpt: "Programming Languages: Python, TypeScript" }],
        }],
      }],
    })
    renderLab()

    fireEvent.change(await screen.findByLabelText("Job description"), {
      target: { value: "Required Python APIs for a backend engineering role." },
    })
    fireEvent.click(screen.getByRole("button", { name: "Preview tailored draft" }))
    await screen.findByText("Verify all claims.")
    fireEvent.change(screen.getByLabelText("Resume template"), {
      target: { value: "tech_developer" },
    })

    expect(screen.getByText("Programming Languages:", { selector: "strong" })).toBeTruthy()
    expect(screen.getByLabelText("Skills draft item 1").value).toBe(
      "Programming Languages: Python, TypeScript",
    )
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
