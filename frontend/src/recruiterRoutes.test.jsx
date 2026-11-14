import { beforeEach, describe, expect, it, vi } from "vitest"
import { render, screen } from "@testing-library/react"

import AppRoutes from "./routes"
import { getCurrentUser } from "./services/api"
import * as recruiter from "./services/recruiterService"

vi.mock("./services/api", () => ({
  getCurrentUser: vi.fn(),
  registerUser: vi.fn(),
  loginUser: vi.fn(),
  uploadResume: vi.fn(),
  getMatchedJobs: vi.fn(),
  getResume: vi.fn(),
  getMyResumes: vi.fn(),
}))

vi.mock("./services/recruiterService", async (importOriginal) => ({
  ...await importOriginal(),
  listJobPostings: vi.fn(),
  getJobPosting: vi.fn(),
  getRankedCandidates: vi.fn(),
  listShortlist: vi.fn(),
  getRecruiterAnalytics: vi.fn(),
  getRecruiterActivity: vi.fn(),
}))

const recruiterUser = {
  user_id: 9,
  name: "Riley Recruiter",
  email: "recruiter@example.test",
  role: "recruiter",
}

const candidateUser = {
  user_id: 7,
  name: "Candidate",
  email: "candidate@example.test",
  role: "candidate",
}

function visit(path) {
  window.history.replaceState({}, "", path)
}

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  localStorage.setItem("access_token", "test-jwt")
  localStorage.setItem("user", JSON.stringify(candidateUser))
  recruiter.listJobPostings.mockResolvedValue([])
  recruiter.getRecruiterActivity.mockResolvedValue([])
  recruiter.getRecruiterAnalytics.mockResolvedValue({
    generated_at: "2026-11-08T12:00:00Z",
    jobs: { total: 0, active: 0 },
    applications: { total: 0, by_status: {} },
    shortlist: { total: 0, by_status: {} },
    definitions: { jobs: "Jobs", applications: "Applications", shortlist: "Shortlist" },
  })
})

describe("recruiter route access", () => {
  it("sends an unauthenticated visitor to login", async () => {
    localStorage.clear()
    visit("/recruiter")
    render(<AppRoutes />)

    expect(await screen.findByRole("heading", { name: "Welcome back" })).toBeTruthy()
    expect(recruiter.listJobPostings).not.toHaveBeenCalled()
    visit("/")
  })

  it("redirects a candidate away from the recruiter dashboard", async () => {
    getCurrentUser.mockResolvedValueOnce(candidateUser)
    visit("/recruiter")
    render(<AppRoutes />)

    expect(await screen.findByRole("link", { name: "Home" })).toBeTruthy()
    expect(recruiter.listJobPostings).not.toHaveBeenCalled()
    visit("/")
  })

  it("redirects a candidate away from a nested recruiter route", async () => {
    getCurrentUser.mockResolvedValueOnce(candidateUser)
    visit("/recruiter/jobs/7/candidates/11")
    render(<AppRoutes />)

    expect(await screen.findByRole("heading", { name: /A clearer path from your skills to your next role/ })).toBeTruthy()
    expect(recruiter.getJobPosting).not.toHaveBeenCalled()
    visit("/")
  })

  it("renders the recruiter dashboard for an authoritative recruiter role", async () => {
    localStorage.setItem("user", JSON.stringify(recruiterUser))
    getCurrentUser.mockResolvedValueOnce(recruiterUser)
    visit("/recruiter")
    render(<AppRoutes />)

    expect(await screen.findByText("No job postings yet")).toBeTruthy()
    expect(recruiter.listJobPostings).toHaveBeenCalledTimes(1)
    expect(screen.getAllByRole("link", { name: "Workspace" }).length).toBeGreaterThan(0)
    expect(screen.getByRole("link", { name: "Candidates" })).toBeTruthy()
    visit("/")
  })

  it("renders the standalone analytics route for an authoritative recruiter", async () => {
    localStorage.setItem("user", JSON.stringify(recruiterUser))
    getCurrentUser.mockResolvedValueOnce(recruiterUser)
    recruiter.getRecruiterAnalytics.mockResolvedValueOnce({
      generated_at: "2026-11-08T12:00:00Z",
      jobs: { total: 2, active: 1 },
      applications: { total: 0, by_status: {} },
      shortlist: { total: 0, by_status: {} },
      definitions: { jobs: "Jobs", applications: "Applications", shortlist: "Shortlist" },
    })
    visit("/recruiter/analytics")
    render(<AppRoutes />)

    expect(await screen.findByRole("heading", { name: "Operational analytics" })).toBeTruthy()
    expect(screen.getAllByRole("link", { name: "Analytics" }).some((link) => link.getAttribute("aria-current") === "page")).toBe(true)
    expect(screen.getAllByRole("link", { name: "Workspace" }).some((link) => link.getAttribute("aria-current") === "page")).toBe(false)
    expect(recruiter.getRecruiterAnalytics).toHaveBeenCalledTimes(1)
    visit("/")
  })

  it("redirects a recruiter away from candidate-only pages", async () => {
    localStorage.setItem("user", JSON.stringify(recruiterUser))
    getCurrentUser.mockResolvedValueOnce(recruiterUser)
    visit("/profile")
    render(<AppRoutes />)

    expect(await screen.findByRole("heading", { name: /A clearer path from your skills to your next role/ })).toBeTruthy()
    visit("/")
  })
})
