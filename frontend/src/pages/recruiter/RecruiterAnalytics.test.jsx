import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"
import RecruiterAnalytics from "./RecruiterAnalytics"
import { getRecruiterAnalytics } from "../../services/recruiterService"

vi.mock("../../services/recruiterService", async (importOriginal) => ({
  ...await importOriginal(),
  getRecruiterAnalytics: vi.fn(),
}))

function renderPage() {
  return render(<MemoryRouter><RecruiterAnalytics /></MemoryRouter>)
}

beforeEach(() => {
  vi.resetAllMocks()
})

describe("Recruiter analytics", () => {
  it("shows persisted counts, definitions, window limits, and no fairness claims", async () => {
    getRecruiterAnalytics.mockResolvedValueOnce({
      generated_at: "2026-11-08T12:00:00Z",
      jobs: { total: 3, active: 2 },
      applications: { total: 4, by_status: { applied: 4 } },
      shortlist: { total: 1, by_status: { shortlisted: 1 } },
      definitions: {
        jobs: "Job postings owned by the authenticated recruiter.",
        applications: "Eligible persisted applications.",
        shortlist: "Persisted shortlist review records.",
      },
    })
    renderPage()

    expect(await screen.findByRole("heading", { name: "Operational analytics" })).toBeTruthy()
    expect(await screen.findByText("Total postings")).toBeTruthy()
    expect(screen.getByText(/Counts summarize persisted records on postings you own/)).toBeTruthy()
    expect(screen.getByText(/all-time totals/)).toBeTruthy()
    expect(screen.getByText(/no date window or cohort filter/)).toBeTruthy()
    expect(screen.getByText(/no fairness, adverse-impact, or hiring-outcome claims/)).toBeTruthy()
    expect(screen.getByText("applied: 4")).toBeTruthy()
  })

  it("offers retry after an analytics read error", async () => {
    getRecruiterAnalytics.mockRejectedValueOnce(new Error("Analytics unavailable."))
      .mockResolvedValueOnce({
        generated_at: "2026-11-08T12:00:00Z",
        jobs: { total: 0, active: 0 },
        applications: { total: 0, by_status: {} },
        shortlist: { total: 0, by_status: {} },
        definitions: { jobs: "Jobs", applications: "Applications", shortlist: "Shortlist" },
      })
    renderPage()

    expect(await screen.findByText("Analytics unavailable.")).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Retry analytics" }))
    expect(await screen.findByText("Total postings")).toBeTruthy()
    expect(getRecruiterAnalytics).toHaveBeenCalledTimes(2)
  })
})
