import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"

import RecruiterApplications from "./RecruiterApplications"
import * as api from "../../services/api"

vi.mock("../../services/api", () => ({
  getRecruiterApplications: vi.fn(),
  updateRecruiterApplication: vi.fn(),
}))

const applications = [{
  id: 12,
  job_posting_id: 3,
  job_title: "Backend Engineer",
  candidate_name: "Candidate",
  candidate_email: "candidate@example.test",
  status: "submitted",
  submitted_at: "2026-01-01T00:00:00",
  updated_at: "2026-01-01T00:00:00",
}]

beforeEach(() => {
  vi.resetAllMocks()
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
})
