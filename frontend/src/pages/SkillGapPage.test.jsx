import { beforeEach, describe, expect, it, vi } from "vitest"
import { render, screen, within } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"
import SkillGapPage from "./SkillGapPage"
import { getMatchedJobs, getMyResumes } from "../services/api"
import { getSkillGap, getSkillGapHistory, getLearningRecommendations } from "../services/skillGapService"

vi.mock("../services/api", () => ({ getMatchedJobs: vi.fn(), getMyResumes: vi.fn() }))
vi.mock("../services/skillGapService", () => ({ getSkillGap: vi.fn(), getSkillGapHistory: vi.fn(), getLearningRecommendations: vi.fn() }))
vi.mock("../services/learningProgressService", () => ({ saveLearningItem: vi.fn() }))

beforeEach(() => {
  vi.clearAllMocks()
  getMyResumes.mockResolvedValue({ resumes: [{ resume_id: 12, filename: "resume.pdf" }] })
  getMatchedJobs.mockResolvedValue({ matches: [{ external_id: "job-1", title: "Backend Engineer", company: "Example", location: "Remote", url: "https://jobs.example.test/1" }] })
  getSkillGap.mockResolvedValue({ status: "ok", resume_id: 12, user_id: 5, requested_external_id: "job-1", job: { external_id: "job-1", title: "Backend Engineer", company: "Example", location: "Remote", url: "https://jobs.example.test/1" }, requirement_source: "job_description_skills", methodology: "Controlled vocabulary", priority_methodology: "Text-signal methodology", matched_skills: ["python"], missing_skills: ["docker"], underrepresented_skills: [], skill_assessments: [{ skill: "docker", status: "missing", priority: "high", priority_reason: "Required wording", job_evidence: "Docker is required." }], candidate_skills: ["Python"], candidate_skill_count: 1, job_skill_count: 2, summary: "One matched skill.", analysis_id: 27, analyzed_at: "2026-11-09T00:00:00" })
  getSkillGapHistory.mockResolvedValue([{ analysis_id: 27, requested_external_id: "job-1", job: { title: "Backend Engineer" }, missing_skills: ["docker"], underrepresented_skills: [], analyzed_at: "2026-11-09T00:00:00" }])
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

  it("shows evidence-backed priority signals and persisted analysis history", async () => {
    render(<MemoryRouter><SkillGapPage /></MemoryRouter>)
    expect(await screen.findByText("Job requirement priority signals")).toBeTruthy()
    expect(screen.getByText("Docker is required.")).toBeTruthy()
    expect(screen.getByText(/Saved to your skill-gap history/)).toBeTruthy()
    screen.getByRole("button", { name: "View saved analyses" }).click()
    const history = await screen.findByRole("region", { name: "Saved skill-gap analyses" })
    expect(getSkillGapHistory).toHaveBeenCalledWith("12")
    expect(within(history).getByText("Backend Engineer")).toBeTruthy()
  })
})
