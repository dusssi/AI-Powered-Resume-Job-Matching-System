import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import CandidateDashboard from "./CandidateDashboard"
import * as api from "../services/api"
import * as skillGap from "../services/skillGapService"

vi.mock("../services/api", () => ({
  getMatchedJobs: vi.fn(),
  getMyResumes: vi.fn(),
  getResume: vi.fn(),
  getOpenApplicationJobs: vi.fn(),
  getCandidateApplications: vi.fn(),
  saveCandidateOpportunity: vi.fn(),
}))

vi.mock("../services/skillGapService", async (importOriginal) => ({
  ...(await importOriginal()),
  getSkillGap: vi.fn(),
  getLearningRecommendations: vi.fn(),
}))

const job = {
  external_id: "IN-PY-1",
  title: "Senior Python Developer",
  company: "TestCo",
  location: "Delhi",
  url: "https://jobs.example.test/IN-PY-1",
  semantic_score: 0.82,
  skill_match: 0.6,
  hybrid_score: 0.75,
  matched_skills: ["python"],
}

const gapOk = {
  status: "ok",
  resume_id: 9,
  user_id: 1,
  requested_external_id: "IN-PY-1",
  job: { external_id: "IN-PY-1", title: "Senior Python Developer", company: "TestCo", location: "Delhi", url: "https://jobs.example.test/IN-PY-1" },
  requirement_source: "job_description_skills",
  methodology: "Job skills were detected in the job description using the application's controlled skill vocabulary.",
  matched_skills: ["python"],
  missing_skills: ["docker"],
  candidate_skills: ["Python"],
  candidate_skill_count: 1,
  job_skill_count: 2,
  summary: "Compared 1 skills from your profile with 2 skills detected in the job description: 1 matched and 1 are new to your profile.",
}

function renderDashboard(initialEntry = "/dashboard?resume_id=9") {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route path="/dashboard" element={<CandidateDashboard />} />
      </Routes>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.setItem("access_token", "test-jwt")
  api.getMyResumes.mockResolvedValue({
    resumes: [
      {
        resume_id: 9,
        filename: "candidate.pdf",
        skills: ["python"],
        extracted_characters: 1200,
        uploaded_at: "2026-10-17T00:00:00",
      },
    ],
  })
  api.getResume.mockResolvedValue({
    resume_id: 9,
    filename: "candidate.pdf",
    skills: ["python"],
    extracted_characters: 1200,
    uploaded_at: "2026-10-17T00:00:00",
  })
  api.getMatchedJobs.mockResolvedValue({
    search_query: "Python Developer",
    matches: [job],
  })
  api.getOpenApplicationJobs.mockResolvedValue([])
  api.getCandidateApplications.mockResolvedValue([])
  api.saveCandidateOpportunity.mockResolvedValue({})
  skillGap.getSkillGap.mockResolvedValue(gapOk)
  skillGap.getLearningRecommendations.mockResolvedValue({
    skill_count: 1,
    recommendations: [
      {
        skill: "docker",
        normalized_skill: "docker",
        resource: {
          title: "Docker documentation",
          provider: "Docker",
          url: "https://docs.docker.com/",
          type: "documentation",
          relevance: "Official Docker documentation.",
        },
        suggestion: null,
      },
    ],
  })
})

describe("candidate dashboard with skill gap (Phase 4)", () => {
  it("preserves the existing MVP flow: resumes, resume details and job matches", async () => {
    renderDashboard()

    expect(await screen.findByText("Your Uploaded Resumes")).toBeTruthy()
    expect(await screen.findByText("Senior Python Developer")).toBeTruthy()
    expect(api.getMatchedJobs).toHaveBeenCalledWith("9", 5)
    expect(api.getResume).toHaveBeenCalledWith("9")
    expect(screen.getByText("Python Developer")).toBeTruthy()
    expect(screen.getByText("75%")).toBeTruthy()
  })

  it("retries failed resume history without presenting a false empty state", async () => {
    api.getMyResumes
      .mockRejectedValueOnce(new Error("History service unavailable"))
      .mockResolvedValueOnce({ resumes: [{ resume_id: 9, filename: "candidate.pdf", skills: ["python"] }] })
    renderDashboard()

    expect(await screen.findByText("History service unavailable")).toBeTruthy()
    expect(screen.queryByText("No resumes uploaded yet")).toBeNull()
    expect(screen.queryByText("Resume #9")).toBeNull()
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))
    expect(await screen.findByText("Resume #9")).toBeTruthy()
    expect(api.getMyResumes).toHaveBeenCalledTimes(2)
  })

  it("preserves signed semantic values and bounds only the decorative bar", async () => {
    api.getMatchedJobs.mockResolvedValueOnce({
      search_query: "Python Developer",
      matches: [{ ...job, semantic_score: -0.2, skill_match: 0.6, hybrid_score: 0.04 }],
    })
    renderDashboard()

    expect(await screen.findByText("Senior Python Developer")).toBeTruthy()
    expect(screen.getByText("-20%")).toBeTruthy()
    expect(screen.getByText("60%")).toBeTruthy()
    expect(screen.getByText("4%")).toBeTruthy()
  })

  it("shows an honest empty state when the backend returns no matches", async () => {
    api.getMatchedJobs.mockResolvedValueOnce({ search_query: "Python Developer", matches: [] })
    renderDashboard()

    expect(await screen.findByText("No matching jobs found")).toBeTruthy()
    expect(screen.queryByText("75%")).toBeNull()
  })

  it("retries failed dashboard data through the existing API", async () => {
    api.getMatchedJobs
      .mockRejectedValueOnce(new Error("Temporary matching failure"))
      .mockResolvedValueOnce({ search_query: "Python Developer", matches: [job] })
    renderDashboard()

    expect(await screen.findByRole("alert")).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))
    expect(await screen.findByText("Senior Python Developer")).toBeTruthy()
    expect(api.getMatchedJobs).toHaveBeenCalledTimes(2)
  })

  it("opens the skill gap panel for a job and closes it again", async () => {
    renderDashboard()
    await screen.findByText("Senior Python Developer")

    const button = screen.getByRole("button", { name: "Skill gap analysis" })
    expect(button.getAttribute("aria-expanded")).toBe("false")

    fireEvent.click(button)

    const panel = await screen.findByRole("region", {
      name: "Skill gap analysis for Senior Python Developer",
    })
    // aria-controls must point at the rendered panel id.
    expect(screen.getByRole("button", { name: "Hide skill gap analysis" }).getAttribute("aria-controls")).toBe(
      panel.getAttribute("id"),
    )
    expect(screen.getByRole("button", { name: "Hide skill gap analysis" })).toBeTruthy()
    expect(within(panel).getByText("Matched skills")).toBeTruthy()
    expect(skillGap.getSkillGap).toHaveBeenCalledWith("9", "IN-PY-1", expect.anything())

    // The missing skill drives the recommendations request.
    await waitFor(() =>
      expect(skillGap.getLearningRecommendations).toHaveBeenCalledWith(["docker"], expect.anything()),
    )

    fireEvent.click(screen.getByRole("button", { name: "Hide skill gap analysis" }))
    await waitFor(() =>
      expect(screen.queryByRole("region", { name: /Skill gap analysis for/ })).toBeNull(),
    )
    expect(skillGap.getSkillGap).toHaveBeenCalledTimes(1)
  })

  it("shows the provider error state inside the panel without breaking the dashboard", async () => {
    skillGap.getSkillGap.mockRejectedValueOnce(
      new skillGap.SkillGapApiError(503, "Job provider is unavailable. Please try again later."),
    )
    renderDashboard()
    await screen.findByText("Senior Python Developer")

    fireEvent.click(screen.getByRole("button", { name: "Skill gap analysis" }))

    expect(
      await screen.findByRole("alert", { name: /Skill gap analysis failed/ }),
    ).toBeTruthy()
    // The rest of the dashboard is still rendered and usable.
    expect(screen.getByText("Senior Python Developer")).toBeTruthy()
    expect(screen.getByRole("link", { name: "View original listing" })).toBeTruthy()
  })

  it("lets candidates request more matches through the results control", async () => {
    renderDashboard()
    await screen.findByText("Senior Python Developer")
    // The default stays five to preserve the MVP behaviour.
    expect(api.getMatchedJobs).toHaveBeenCalledWith("9", 5)

    fireEvent.change(screen.getByLabelText("Results to show"), {
      target: { value: "10" },
    })

    await waitFor(() =>
      expect(api.getMatchedJobs).toHaveBeenCalledWith("9", 10)
    )
  })

  it("does not render a broken external action when the provider URL is unavailable", async () => {
    api.getMatchedJobs.mockResolvedValueOnce({
      search_query: "Python Developer",
      matches: [{ ...job, url: "javascript:alert(1)" }],
    })
    renderDashboard()

    expect(await screen.findByText("Senior Python Developer")).toBeTruthy()
    expect(screen.getByText("External listing link unavailable")).toBeTruthy()
    expect(screen.queryByRole("link", { name: "View original listing" })).toBeNull()
  })

  it("links each match to its honest job detail page", async () => {
    renderDashboard()
    await screen.findByText("Senior Python Developer")

    const titleLink = screen.getByRole("link", {
      name: "Senior Python Developer",
    })
    expect(titleLink.getAttribute("href")).toBe(
      "/jobs/IN-PY-1?resume_id=9"
    )
  })

  it("saves recruiter opportunities without a selected resume", async () => {
    api.getOpenApplicationJobs.mockResolvedValueOnce([
      { job_posting_id: 17, title: "Recruiter Posting Engineer", company: "Northstar Labs" },
    ])
    renderDashboard("/dashboard")

    fireEvent.click(await screen.findByRole("button", { name: "Save opportunity" }))

    expect(await screen.findByRole("button", { name: "Saved to applications" })).toBeTruthy()
    expect(api.saveCandidateOpportunity).toHaveBeenCalledWith({ jobPostingId: 17 })
    expect(api.getMatchedJobs).not.toHaveBeenCalled()
  })

  it("shows recent application activity from persisted status history", async () => {
    api.getCandidateApplications.mockImplementation((filters = {}) => {
      if (filters.status === "saved") return Promise.resolve([])
      return Promise.resolve([{
        id: 41,
        job_title: "ML Engineer",
        job_company: "Acme",
        status: "interview",
        last_activity_at: "2026-11-10T10:00:00Z",
        status_history: [
          { status: "applied", changed_at: "2026-11-09T10:00:00Z", changed_by: 41 },
          { status: "interview", changed_at: "2026-11-10T10:00:00Z", changed_by: 99 },
        ],
      }])
    })
    renderDashboard("/dashboard")
    expect(await screen.findByText("Application submitted")).toBeTruthy()
    expect(screen.getByText("Interview stage")).toBeTruthy()
    expect(screen.getAllByText("ML Engineer · Acme").length).toBeGreaterThan(0)
    expect(screen.queryByText(/changed_by/i)).toBeNull()
  })

  it("hydrates saved recruiter opportunities from the application API", async () => {
    api.getOpenApplicationJobs.mockResolvedValueOnce([
      { job_posting_id: 17, title: "Recruiter Posting Engineer", company: "Northstar Labs" },
    ])
    api.getCandidateApplications.mockResolvedValueOnce([{ job_posting_id: 17 }])

    renderDashboard("/dashboard")

    expect(await screen.findByRole("button", { name: "Saved to applications" })).toBeTruthy()
    expect(api.getCandidateApplications).toHaveBeenCalledWith({ status: "saved" })
  })

  it("retries discovery failures without showing a false empty state", async () => {
    api.getOpenApplicationJobs
      .mockRejectedValueOnce(new Error("Opportunity service unavailable"))
      .mockResolvedValueOnce([
        { job_posting_id: 17, title: "Recruiter Posting Engineer", company: "Northstar Labs" },
      ])
    renderDashboard("/dashboard")

    expect(await screen.findByText("Opportunity service unavailable")).toBeTruthy()
    expect(screen.queryByText("No active recruiter postings are available right now.")).toBeNull()
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))

    expect(await screen.findByText("Recruiter Posting Engineer")).toBeTruthy()
    expect(api.getOpenApplicationJobs).toHaveBeenCalledTimes(2)
  })
})
