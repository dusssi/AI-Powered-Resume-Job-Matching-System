import { fireEvent, render, screen } from "@testing-library/react"
import { beforeEach, describe, expect, it, vi } from "vitest"
import ATSAnalysis from "./ATSAnalysis"
import { analyzeResumeATS, getMyResumes } from "../services/api"

vi.mock("../services/api", () => ({
  analyzeResumeATS: vi.fn(),
  getMyResumes: vi.fn(),
}))

beforeEach(() => {
  vi.clearAllMocks()
  getMyResumes.mockResolvedValue({
    resumes: [{ resume_id: 7, filename: "candidate.pdf" }],
  })
})

describe("ATS analysis page", () => {
  it("submits a saved resume and displays scored dimensions", async () => {
    analyzeResumeATS.mockResolvedValue({
      overall_score: 72.5,
      methodology: {
        limitations: "Not a hiring prediction.",
        weight_normalization: "Remaining weights are normalized.",
      },
      dimensions: {
        required_terms: { score: 50, weight: 50, missing: ["sql"] },
      },
    })
    render(<ATSAnalysis />)
    fireEvent.change(await screen.findByLabelText("Job description"), {
      target: { value: "Required skills: Python and SQL for backend engineering." },
    })
    fireEvent.click(screen.getByRole("button", { name: "Analyze match" }))
    expect(await screen.findByText("Analysis results")).toBeTruthy()
    expect(screen.getByText("72.5")).toBeTruthy()
    expect(screen.getByText("sql")).toBeTruthy()
    expect(analyzeResumeATS).toHaveBeenCalledWith({
      resumeId: "7",
      resumeText: undefined,
      jobDescription: "Required skills: Python and SQL for backend engineering.",
    })
  })

  it("shows analysis errors explicitly", async () => {
    analyzeResumeATS.mockRejectedValue(new Error("Job description is too short."))
    render(<ATSAnalysis />)
    fireEvent.change(await screen.findByLabelText("Job description"), {
      target: { value: "A valid enough job description for comparison." },
    })
    fireEvent.click(screen.getByRole("button", { name: "Analyze match" }))
    expect(await screen.findByText("Job description is too short.")).toBeTruthy()
  })
})
