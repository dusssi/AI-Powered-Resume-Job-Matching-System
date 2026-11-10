import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"
import GapPriorityList from "./GapPriorityList"

describe("GapPriorityList", () => {
  it("shows missing and underrepresented priority evidence", () => {
    render(<GapPriorityList methodology="Priority is inferred from job-description wording." assessments={[
      { skill: "Python", status: "missing", priority: "high", priority_reason: "Repeated in required qualifications", job_evidence: "Python required" },
      { skill: "SQL", status: "underrepresented", priority: "medium", priority_reason: "Listed as preferred" },
      { skill: "Git", status: "matched", priority: "low" },
    ]} />)
    expect(screen.getByRole("region", { name: "Job requirement priorities" })).toBeTruthy()
    expect(screen.getByText("Python required")).toBeInTheDocument()
    expect(screen.getByText("Beginner proficiency recorded")).toBeInTheDocument()
    expect(screen.queryByText("Git")).toBeNull()
  })
  it("renders nothing when all skills are matched", () => {
    const { container } = render(<GapPriorityList assessments={[{ skill: "Python", status: "matched" }]} />)
    expect(container.innerHTML).toBe("")
  })
})
