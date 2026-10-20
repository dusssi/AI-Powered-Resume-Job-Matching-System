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

function renderDashboard() {
  return render(
    <MemoryRouter initialEntries={["/dashboard?resume_id=9"]}>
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
    expect(screen.getByRole("link", { name: "View Job" })).toBeTruthy()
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
})
