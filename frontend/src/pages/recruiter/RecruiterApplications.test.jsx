import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"

import RecruiterApplications from "./RecruiterApplications"
import * as api from "../../services/api"

vi.mock("../../services/api", () => ({
  getRecruiterApplications: vi.fn(),
  previewRecruiterApplicationResume: vi.fn(),
  updateRecruiterApplication: vi.fn(),
}))

const applications = [{
  id: 12,
  job_posting_id: 3,
  job_title: "Backend Engineer",
  candidate_name: "Candidate",
  candidate_email: "candidate@example.test",
  candidate_phone: "+1 555 0111",
  candidate_location: "Seattle, WA",
  resume_available: true,
  resume_name: "Approved resume",
  blind_hiring: false,
  cover_letter: "I am interested in the position.",
  candidate_profile: {
    skills: [{ name: "Python", proficiency: "advanced" }],
    experience: [{ title: "Engineer", company: "Example", start_date: "2020-01-01", is_current: true }],
    education: [],
    projects: [],
    certifications: [],
  },
  status_history: [{ status: "submitted", actor: "candidate", at: "2026-01-01T00:00:00" }],
  status: "submitted",
  submitted_at: "2026-01-01T00:00:00",
  updated_at: "2026-01-01T00:00:00",
}]

beforeEach(() => {
  vi.resetAllMocks()
  URL.createObjectURL = vi.fn(() => "blob:submitted-resume")
  URL.revokeObjectURL = vi.fn()
  api.getRecruiterApplications.mockResolvedValue(applications)
})

describe("Recruiter applications page", () => {
  it("lists owned-posting applicants and updates application status", async () => {
    api.updateRecruiterApplication.mockResolvedValue({ id: 12, status: "interview" })
    render(<RecruiterApplications />)

    expect(await screen.findByText("candidate@example.test")).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "interview" }))
    await waitFor(() => {
      expect(api.updateRecruiterApplication).toHaveBeenCalledWith(12, "interview")
    })
    expect(api.getRecruiterApplications).toHaveBeenCalledTimes(2)
  })

  it("shows candidate profile and previews only the submitted resume", async () => {
    api.previewRecruiterApplicationResume.mockResolvedValue({
      blob: new Blob(["pdf"], { type: "application/pdf" }),
    })
    render(<RecruiterApplications />)

    expect(await screen.findByText("candidate@example.test")).toBeTruthy()
    fireEvent.click(screen.getByText("View candidate experience and qualifications"))
    expect(await screen.findByText(/Engineer — Example/)).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Open submitted resume" }))
    expect(await screen.findByTitle("Submitted resume for Backend Engineer")).toBeTruthy()
    expect(api.previewRecruiterApplicationResume).toHaveBeenCalledWith(12)
  })

  it("does not offer resume access while blind hiring is enabled", async () => {
    api.getRecruiterApplications.mockResolvedValue([{
      ...applications[0],
      candidate_name: "Hidden candidate",
      candidate_email: "Hidden",
      resume_available: false,
      blind_hiring: true,
      cover_letter: "",
    }])
    render(<RecruiterApplications />)

    expect(await screen.findByText("Hidden candidate")).toBeTruthy()
    expect(screen.getByText("Resume access is hidden while blind hiring is enabled.")).toBeTruthy()
    expect(screen.queryByRole("button", { name: "Open submitted resume" })).toBeNull()
  })
})
