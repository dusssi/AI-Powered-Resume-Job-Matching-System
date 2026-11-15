import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { AuthProvider } from "../context/AuthProvider"
import JobDetailPage from "./JobDetail"
import * as api from "../services/api"
import * as skillGapService from "../services/skillGapService"

vi.mock("../services/api", () => ({
  createApplication: vi.fn(),
  getMatchedJobs: vi.fn(),
}))

vi.mock("../services/skillGapService", () => ({
  getSkillGap: vi.fn(),
  getLearningRecommendations: vi.fn(),
}))

const matchJob = {
  external_id: "IN-PY-1",
  title: "Senior Python Developer",
  company: "TechCorp",
  location: "Bengaluru",
  url: "https://jobs.example.test/IN-PY-1",
  semantic_score: 0.82,
  skill_match: 0.65,
  hybrid_score: 0.77,
  matched_skills: ["python", "sql"],
}

const gapOk = {
  status: "ok",
  resume_id: 9,
  user_id: 1,
  requested_external_id: "IN-PY-1",
  job: {
    external_id: "IN-PY-1",
    title: "Senior Python Developer",
    company: "TechCorp",
    location: "Bengaluru",
    url: "https://jobs.example.test/IN-PY-1",
  },
  requirement_source: "job_description_skills",
  methodology:
    "Job skills were detected in the job description using the application's controlled skill vocabulary.",
  matched_skills: ["python"],
  missing_skills: ["docker"],
  candidate_skills: ["Python"],
  candidate_skill_count: 1,
  job_skill_count: 2,
  summary: "Compared 1 skill from your profile with 2 skills detected in the job description: 1 matched and 1 is new to your profile.",
}

const recs = {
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
        relevance: "Official Docker documentation for containers, images and the CLI.",
      },
      suggestion: null,
    },
  ],
}

function renderJobDetail(query = "resume_id=9") {
  return render(
    <MemoryRouter initialEntries={[`/jobs/IN-PY-1?${query}`]}>
      <AuthProvider>
        <Routes>
          <Route path="/jobs/:externalId" element={<JobDetailPage />} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>
  )
}

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
})

describe("JobDetail page", () => {
  it("shows the job details and the 70/30 score breakdown", async () => {
    api.getMatchedJobs.mockResolvedValueOnce({
      resume_id: 9,
      user_id: 1,
      search_query: "python developer",
      results_count: 1,
      matches: [matchJob],
    })
    skillGapService.getSkillGap.mockResolvedValueOnce(gapOk)
    skillGapService.getLearningRecommendations.mockResolvedValueOnce(recs)

    renderJobDetail()

    expect(await screen.findByText("Senior Python Developer")).toBeTruthy()
    expect(screen.getByText(/TechCorp · Bengaluru/)).toBeTruthy()
    expect(
      screen.getByRole("link", { name: "View job" }).getAttribute("href")
    ).toBe("https://jobs.example.test/IN-PY-1")

    expect(screen.getByText("Why this job matches")).toBeTruthy()
    expect(
      screen.getByText(/semantic similarity \(70% weight\) and skill compatibility \(30% weight\)/)
    ).toBeTruthy()
    expect(screen.getByText("Overall match score")).toBeTruthy()
    expect(screen.getByText("77%")).toBeTruthy()
    expect(screen.getByText("82%")).toBeTruthy()
    expect(screen.getByText("65%")).toBeTruthy()
    expect(
      screen.getByText(/Skills your resume and this job share/)
    ).toBeTruthy()
    const sharedSection = screen
      .getByText("Skills your resume and this job share")
      .closest("div")
    expect(within(sharedSection).getByText("python")).toBeTruthy()
    expect(within(sharedSection).getByText("sql")).toBeTruthy()
  })

  it("requests the wider top-20 result set for the resume", async () => {
    api.getMatchedJobs.mockResolvedValueOnce({ matches: [matchJob] })
    skillGapService.getSkillGap.mockResolvedValueOnce(gapOk)
    skillGapService.getLearningRecommendations.mockResolvedValueOnce(recs)

    renderJobDetail()

    await screen.findByText("Senior Python Developer")
    expect(api.getMatchedJobs).toHaveBeenCalledWith("9", 20)
  })

  it("can save a matched job to the candidate's application tracker", async () => {
    api.getMatchedJobs.mockResolvedValueOnce({ matches: [matchJob] })
    api.createApplication.mockResolvedValueOnce({ id: 11, status: "saved" })
    skillGapService.getSkillGap.mockResolvedValueOnce(gapOk)
    skillGapService.getLearningRecommendations.mockResolvedValueOnce(recs)

    renderJobDetail()

    fireEvent.click(await screen.findByRole("button", { name: "Save job" }))
    await waitFor(() => {
      expect(api.createApplication).toHaveBeenCalledWith({
        external_job_id: "IN-PY-1",
        resume_id: 9,
        action: "save",
      })
    })
    expect(await screen.findByRole("status")).toBeTruthy()
  })

  it("renders the skill-gap panel for the job", async () => {
    api.getMatchedJobs.mockResolvedValueOnce({ matches: [matchJob] })
    skillGapService.getSkillGap.mockResolvedValueOnce(gapOk)
    skillGapService.getLearningRecommendations.mockResolvedValueOnce(recs)

    renderJobDetail()

    const panel = await screen.findByRole(
      "region",
      { name: "Skill gap analysis for Senior Python Developer" }
    )
    expect(within(panel).getByText("Missing skills")).toBeTruthy()
    const missingSection = within(panel)
      .getByText("Missing skills")
      .closest("div")
    expect(within(missingSection).getByText("docker")).toBeTruthy()
    // Recommendations load after the gap itself, so wait.
    expect(
      await within(panel).findByRole("link", {
        name: "Docker documentation",
      })
    ).toBeTruthy()
  })

  it("shows an honest notice when the job is not among the top matches", async () => {
    api.getMatchedJobs.mockResolvedValueOnce({ matches: [] })
    skillGapService.getSkillGap.mockResolvedValueOnce(gapOk)
    skillGapService.getLearningRecommendations.mockResolvedValueOnce(recs)

    renderJobDetail()

    expect(
      await screen.findByText("Match score unavailable")
    ).toBeTruthy()
    expect(
      screen.getByText(/not among the top 20 matches/)
    ).toBeTruthy()
    // The skill-gap panel still renders independently.
    expect(
      await screen.findByRole("region", {
        name: "Skill gap analysis for Senior Python Developer",
      })
    ).toBeTruthy()
  })

  it("shows an error state with a retry that re-requests the match", async () => {
    api.getMatchedJobs
      .mockRejectedValueOnce(new Error("Job provider is unavailable."))
      .mockResolvedValueOnce({ matches: [matchJob] })
    skillGapService.getSkillGap.mockResolvedValue(gapOk)
    skillGapService.getLearningRecommendations.mockResolvedValue(recs)

    renderJobDetail()

    const alert = await screen.findByRole("alert")
    expect(alert.textContent).toMatch("Job provider is unavailable.")

    fireEvent.click(screen.getByRole("button", { name: "Try again" }))
    await waitFor(() => expect(api.getMatchedJobs).toHaveBeenCalledTimes(2))
    expect(await screen.findByText("Senior Python Developer")).toBeTruthy()
  })

  it("explains that no resume was selected", () => {
    renderJobDetail("")

    expect(screen.getByText("No resume selected")).toBeTruthy()
    expect(api.getMatchedJobs).not.toHaveBeenCalled()
  })
})
