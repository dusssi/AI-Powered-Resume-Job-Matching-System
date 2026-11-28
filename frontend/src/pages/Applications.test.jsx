import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"

import Applications from "./Applications"
import * as api from "../services/api"
import * as profileService from "../services/profileService"

vi.mock("../services/api", () => ({
  createApplication: vi.fn(),
  getAvailableJobDetails: vi.fn(),
  getAvailableJobs: vi.fn(),
  getCurrentUser: vi.fn(),
  getMyApplications: vi.fn(),
  getMyResumes: vi.fn(),
  getResumeReview: vi.fn(),
  listResumeVersions: vi.fn(),
  previewOriginalResume: vi.fn(),
  previewVersionPdf: vi.fn(),
  updateMyApplication: vi.fn(),
}))

vi.mock("../services/profileService", () => ({
  getProfile: vi.fn(),
  isMissingProfileError: vi.fn(() => false),
}))

const job = {
  id: 4,
  title: "Backend Engineer",
  company: "Example Co",
  location: "Remote",
  work_mode: "remote",
  employment_type: "full_time",
  description: "Build Python services.\nOwn production reliability.",
  required_skills: ["Python", "FastAPI"],
  details: {
    preferred_skills: ["PostgreSQL"],
    experience_level: "senior",
    salary_min: 120000,
    salary_max: 150000,
    salary_currency: "USD",
    application_deadline: "2099-12-31",
  },
  is_active: true,
  created_at: "2026-01-01T00:00:00",
}

function renderPage() {
  return render(<MemoryRouter><Applications /></MemoryRouter>)
}

async function openApplication() {
  await screen.findByText("Backend Engineer")
  fireEvent.click(screen.getByRole("button", { name: /Backend Engineer/ }))
  expect(await screen.findByText("Full job posting")).toBeTruthy()
  fireEvent.click(screen.getByRole("button", { name: "Apply" }))
  expect(await screen.findByText("Step 1: Requirements")).toBeTruthy()
}

beforeEach(() => {
  vi.resetAllMocks()
  URL.createObjectURL = vi.fn(() => "blob:resume-preview")
  URL.revokeObjectURL = vi.fn()
  api.getMyApplications.mockResolvedValue([])
  api.getAvailableJobs.mockResolvedValue({ items: [job], total: 1, page: 1, page_size: 12 })
  api.getAvailableJobDetails.mockResolvedValue(job)
  api.getCurrentUser.mockResolvedValue({ id: 8, name: "Taylor Candidate", email: "taylor@example.test" })
  api.getMyResumes.mockResolvedValue({
    resumes: [{ resume_id: 18, filename: "backend-resume.pdf", skills: ["Python"] }],
  })
  api.listResumeVersions.mockResolvedValue([])
  api.getResumeReview.mockResolvedValue({
    filename: "backend-resume.pdf",
    extracted_text: "Taylor Candidate\nPython backend experience",
  })
  api.previewVersionPdf.mockResolvedValue({ blob: new Blob(["pdf"], { type: "application/pdf" }) })
  api.previewOriginalResume.mockResolvedValue({
    blob: new Blob(["resume text"], { type: "text/plain" }),
  })
  api.createApplication.mockResolvedValue({ id: 10, status: "submitted" })
  profileService.getProfile.mockResolvedValue({
    phone: "+1 555 0100",
    current_city: "Seattle",
    current_state: "WA",
    current_country: "US",
  })
})

describe("Applications page", () => {
  it("shows complete recruiter details and does not submit when Apply opens the review flow", async () => {
    const { container } = renderPage()

    await openApplication()
    expect(screen.getByText(/Build Python services\.\s+Own production reliability\./)).toBeTruthy()
    expect(container.textContent).toContain("USD")
    expect(container.textContent).toContain("1,50,000")
    expect(api.createApplication).not.toHaveBeenCalled()
    expect(api.getAvailableJobDetails).toHaveBeenCalledWith(4)
  })

  it("requires resume preview and explicit final confirmation before submitting", async () => {
    renderPage()
    await openApplication()
    fireEvent.click(screen.getByRole("button", { name: "Continue to resume selection" }))
    const originalResume = await screen.findByRole("radio", { name: /Original — backend-resume.pdf/ })
    fireEvent.click(originalResume)
    fireEvent.click(screen.getByRole("button", { name: "Preview selected resume" }))
    expect(await screen.findByText(/Python backend experience/)).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Continue to candidate details" }))
    expect(screen.getByText("Taylor Candidate")).toBeTruthy()
    fireEvent.change(screen.getByLabelText("Optional cover letter"), {
      target: { value: "I am interested in this role." },
    })
    fireEvent.click(screen.getByRole("button", { name: "Review final application" }))
    const submit = screen.getByRole("button", { name: "Submit application" })
    expect(submit.disabled).toBe(true)
    fireEvent.click(screen.getByRole("checkbox", {
      name: /I reviewed this application and confirm the selected resume/,
    }))
    expect(submit.disabled).toBe(false)
    fireEvent.click(submit)

    await waitFor(() => {
      expect(api.createApplication).toHaveBeenCalledWith({
        job_posting_id: 4,
        resume_id: 18,
        notes: "I am interested in this role.",
        action: "apply",
      })
    })
  })

  it("offers only approved reviewed versions and submits the selected immutable version", async () => {
    api.listResumeVersions.mockResolvedValue([
      { id: 70, version_number: 3, variant_name: "Approved tailored", approval_status: "approved", review_confirmed: true },
      { id: 71, version_number: 4, variant_name: "Unapproved draft", approval_status: "draft", review_confirmed: false },
      { id: 72, version_number: 5, variant_name: "Not reviewed", approval_status: "approved", review_confirmed: false },
    ])
    renderPage()
    await openApplication()
    fireEvent.click(screen.getByRole("button", { name: "Continue to resume selection" }))
    const approved = await screen.findByRole("radio", { name: /Approved version — Approved tailored/ })
    fireEvent.click(approved)
    expect(screen.queryByText(/Unapproved draft/)).toBeNull()
    expect(screen.queryByText(/Not reviewed/)).toBeNull()
    fireEvent.click(screen.getByRole("button", { name: "Preview selected resume" }))
    expect(await screen.findByTitle("Approved resume PDF preview")).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Continue to candidate details" }))
    fireEvent.click(screen.getByRole("button", { name: "Review final application" }))
    fireEvent.click(screen.getByRole("checkbox", {
      name: /I reviewed this application and confirm the selected resume/,
    }))
    fireEvent.click(screen.getByRole("button", { name: "Submit application" }))

    await waitFor(() => {
      expect(api.createApplication).toHaveBeenCalledWith({
        job_posting_id: 4,
        resume_id: 18,
        resume_version_id: 70,
        notes: "",
        action: "apply",
      })
    })
  })

  it("saves a posting without submitting or sending a resume", async () => {
    renderPage()
    await screen.findByText("Backend Engineer")
    fireEvent.click(screen.getByRole("button", { name: /Backend Engineer/ }))
    await screen.findByText("Full job posting")
    fireEvent.click(screen.getByRole("button", { name: "Save job" }))
    await waitFor(() => {
      expect(api.createApplication).toHaveBeenCalledWith({
        job_posting_id: 4,
        action: "save",
      })
    })
  })

  it("shows application submission errors", async () => {
    api.createApplication.mockRejectedValue(new Error("The application deadline has passed."))
    renderPage()
    await openApplication()
    fireEvent.click(screen.getByRole("button", { name: "Continue to resume selection" }))
    fireEvent.click(await screen.findByRole("radio", { name: /Original — backend-resume.pdf/ }))
    fireEvent.click(screen.getByRole("button", { name: "Preview selected resume" }))
    await screen.findByText(/Python backend experience/)
    fireEvent.click(screen.getByRole("button", { name: "Continue to candidate details" }))
    fireEvent.click(screen.getByRole("button", { name: "Review final application" }))
    fireEvent.click(screen.getByRole("checkbox", {
      name: /I reviewed this application and confirm the selected resume/,
    }))
    fireEvent.click(screen.getByRole("button", { name: "Submit application" }))
    expect(await screen.findByRole("alert")).toBeTruthy()
    expect(screen.getByText("The application deadline has passed.")).toBeTruthy()
  })
})
