import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"
import CandidatePipeline from "./CandidatePipeline"

describe("CandidatePipeline", () => {
  it("combines submitted and applied states and excludes saved opportunities", () => {
    render(<CandidatePipeline byStatus={{ submitted: 2, applied: 3, interview: 1, saved: 8 }} />)
    expect(screen.getByText("5")).toBeTruthy()
    expect(screen.getByText("1")).toBeTruthy()
    expect(screen.getByText("6 recruiter-visible applications")).toBeTruthy()
    expect(screen.queryByText("8")).toBeNull()
  })
})
