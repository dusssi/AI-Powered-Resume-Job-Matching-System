import { beforeEach, describe, expect, it, vi } from "vitest"
import { render, screen } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"
import SkillGapPage from "./SkillGapPage"
import { getMatchedJobs, getMyResumes } from "../services/api"
import { getSkillGap, getLearningRecommendations } from "../services/skillGapService"

vi.mock("../services/api", () => ({ getMatchedJobs: vi.fn(), getMyResumes: vi.fn() }))
vi.mock("../services/skillGapService", () => ({ getSkillGap: vi.fn(), getLearningRecommendations: vi.fn() }))
vi.mock("../services/learningProgressService", () => ({ saveLearningItem: vi.fn() }))

beforeEach(() => {
  vi.clearAllMocks()
  getMyResumes.mockResolvedValue({ resumes: [{ resume_id: 12, filename: "resume.pdf" }] })
  getMatchedJobs.mockResolvedValue({ matches: [{ external_id: "job-1", title: "Backend Engineer", company: "Example", location: "Remote", url: "https://jobs.example.test/1" }] })
  getSkillGap.mockResolvedValue({ status: "ok", resume_id: 12, user_id: 5, requested_external_id: "job-1", job: { external_id: "job-1", title: "Backend Engineer", company: "Example", location: "Remote", url: "https://jobs.example.test/1" }, requirement_source: "job_description_skills", methodology: "Controlled vocabulary", matched_skills: ["python"], missing_skills: [], underrepresented_skills: [], candidate_skills: ["Python"], candidate_skill_count: 1, job_skill_count: 1, summary: "One matched skill." })
  getLearningRecommendations.mockResolvedValue({ recommendations: [] })
})

describe("SkillGapPage", () => {
  it("loads owner resumes and matched jobs, then renders the selected job analysis", async () => {
    render(<MemoryRouter><SkillGapPage /></MemoryRouter>)
    expect(await screen.findByText("Matched skills")).toBeTruthy()
    expect(getMatchedJobs).toHaveBeenCalledWith("12", 50)
    expect(getSkillGap).toHaveBeenCalledWith("12", "job-1", expect.any(Object))
  })

  it("shows a retryable error when resume history cannot load", async () => {
    getMyResumes.mockRejectedValueOnce(new Error("History unavailable"))
    render(<MemoryRouter><SkillGapPage /></MemoryRouter>)
    expect((await screen.findByRole("alert")).textContent).toContain("History unavailable")
    expect(screen.getByRole("button", { name: "Retry" })).toBeTruthy()
  })
})
