import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"

import RecruiterCandidateDirectory from "./RecruiterCandidateDirectory"
import CandidateFilters from "../../components/recruiter/CandidateFilters"
import * as recruiter from "../../services/recruiterService"
import {
  makeCandidateSummary,
  makeJob,
} from "../../test/recruiterFixtures"

vi.mock("../../services/recruiterService", async (importOriginal) => ({
  ...await importOriginal(),
  listJobPostings: vi.fn(),
  searchCandidates: vi.fn(),
}))

function renderDirectory(path = "/recruiter/candidates") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/recruiter/candidates" element={<RecruiterCandidateDirectory />} />
        <Route path="/recruiter" element={<p>Dashboard destination</p>} />
        <Route path="/recruiter/jobs/:jobId" element={<p>Workspace destination</p>} />
        <Route
          path="/recruiter/jobs/:jobId/candidates/:candidateId"
          element={<p>Detail destination</p>}
        />
      </Routes>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  vi.resetAllMocks()
  recruiter.listJobPostings.mockResolvedValue([makeJob()])
  recruiter.searchCandidates.mockResolvedValue([makeCandidateSummary()])
})

describe("Recruiter candidate directory", () => {
  it("does not submit retained identity search text after blind review is enabled", () => {
    const onApply = vi.fn()
    const { rerender } = render(
      <CandidateFilters blind={false} onApply={onApply} />,
    )

    fireEvent.change(screen.getByLabelText("Search"), {
      target: { value: "Aarav Sharma" },
    })
    fireEvent.change(screen.getByLabelText("Skill"), {
      target: { value: "Python" },
    })

    rerender(<CandidateFilters blind onApply={onApply} />)
    expect(screen.getByLabelText("Search").disabled).toBe(true)

    fireEvent.click(screen.getByRole("button", { name: "Apply filters" }))

    expect(onApply).toHaveBeenCalledWith({ skill: "Python" })
    expect(onApply).not.toHaveBeenCalledWith(
      expect.objectContaining({ q: expect.any(String) }),
    )
  })

  it("loads the directory and selects an active posting for profile context", async () => {
    renderDirectory()

    expect(await screen.findByText("Aarav Sharma")).toBeTruthy()
    expect(screen.getByRole("combobox", { name: "Review against job" }).value).toBe("7")
    expect(screen.getByText("1 candidate found")).toBeTruthy()
    expect(screen.getByText("Location not provided")).toBeTruthy()
    expect(screen.getByText("1 submitted resume")).toBeTruthy()

    const link = screen.getByRole("link", { name: "View profile for Aarav Sharma" })
    expect(link.getAttribute("href")).toBe("/recruiter/jobs/7/candidates/11")
    expect(recruiter.searchCandidates).toHaveBeenCalledWith(
      {},
      expect.objectContaining({ signal: expect.any(AbortSignal), jobId: "7" }),
    )
  })

  it("waits for the posting context before querying the directory", async () => {
    let resolvePostings
    recruiter.listJobPostings.mockReturnValueOnce(
      new Promise((resolve) => { resolvePostings = resolve }),
    )
    renderDirectory()

    expect(recruiter.searchCandidates).not.toHaveBeenCalled()

    resolvePostings([makeJob()])

    await waitFor(() => expect(recruiter.searchCandidates).toHaveBeenCalled())
    expect(recruiter.searchCandidates).toHaveBeenCalledWith(
      {},
      expect.objectContaining({ jobId: "7" }),
    )
  })

  it("reloads the directory when the review posting changes", async () => {
    recruiter.listJobPostings.mockResolvedValue([
      makeJob(),
      makeJob({ id: 8, title: "Data Analyst" }),
    ])
    renderDirectory()
    await screen.findByText("Aarav Sharma")

    fireEvent.change(screen.getByRole("combobox", { name: "Review against job" }), {
      target: { value: "8" },
    })

    await waitFor(() =>
      expect(recruiter.searchCandidates).toHaveBeenCalledWith(
        {},
        expect.objectContaining({ jobId: "8" }),
      ),
    )
  })

  it("honours an existing job_id query when it belongs to the recruiter", async () => {
    recruiter.listJobPostings.mockResolvedValue([
      makeJob(),
      makeJob({ id: 8, title: "Data Analyst" }),
    ])
    renderDirectory("/recruiter/candidates?job_id=8")

    await screen.findByText("Aarav Sharma")
    expect(screen.getByRole("combobox", { name: "Review against job" }).value).toBe("8")
    expect(recruiter.searchCandidates).toHaveBeenCalledWith(
      {},
      expect.objectContaining({ jobId: "8" }),
    )
  })

  it("sends supported filters and resets to an unfiltered search", async () => {
    renderDirectory()
    await screen.findByText("Aarav Sharma")

    fireEvent.change(screen.getByLabelText("Search"), { target: { value: "  Python  " } })
    fireEvent.change(screen.getByLabelText("Skill"), { target: { value: " FastAPI " } })
    fireEvent.click(screen.getByRole("button", { name: "Apply filters" }))

    await waitFor(() => expect(recruiter.searchCandidates).toHaveBeenLastCalledWith(
      { q: "Python", skill: "FastAPI" },
      expect.any(Object),
    ))

    fireEvent.click(screen.getByRole("button", { name: "Reset" }))
    await waitFor(() => expect(recruiter.searchCandidates).toHaveBeenLastCalledWith(
      {},
      expect.any(Object),
    ))
    expect(screen.getByLabelText("Search").value).toBe("")
    expect(screen.getByLabelText("Experience level").disabled).toBe(true)
    expect(screen.getByLabelText("Preferred domain").disabled).toBe(true)
  })

  it("masks directory identities when the selected posting is blind", async () => {
    recruiter.listJobPostings.mockResolvedValue([makeJob({ is_blind: true })])
    recruiter.searchCandidates.mockResolvedValue([
      makeCandidateSummary({
        user_id: null,
        candidate_ref: "7b0e4546-8a09-4e56-976e-7dc5f2e6480d",
        latest_resume_id: null,
        name: "Hidden candidate",
        current_city: null,
      }),
    ])
    renderDirectory()

    expect(await screen.findByText("Hidden candidate")).toBeTruthy()
    expect(screen.queryByText("Aarav Sharma")).toBeNull()
    expect(screen.queryByText("Pune, Maharashtra, India")).toBeNull()
    expect(screen.getByText(/Only candidates with an approved application/)).toBeTruthy()
    expect(screen.getByText(/Location hidden during blind review/)).toBeTruthy()
    expect(screen.getByRole("link", { name: "View profile for Hidden candidate" }).getAttribute("href"))
      .toBe("/recruiter/jobs/7/candidates/7b0e4546-8a09-4e56-976e-7dc5f2e6480d")
  })

  it("does not search candidates until an owned posting is loaded", async () => {
    recruiter.listJobPostings
      .mockRejectedValueOnce(new recruiter.RecruiterApiError(500, "Postings unavailable."))
      .mockResolvedValueOnce([makeJob()])
    renderDirectory()

    expect(await screen.findByText("Postings unavailable.")).toBeTruthy()
    expect(screen.queryByText("Aarav Sharma")).toBeNull()
    expect(recruiter.searchCandidates).not.toHaveBeenCalled()
    expect(screen.queryByRole("link", { name: "View profile for Aarav Sharma" })).toBeNull()
    expect(screen.getByText(/Retry the job postings above to open profiles/)).toBeTruthy()

    fireEvent.click(screen.getByRole("button", { name: "Retry job postings" }))
    expect(await screen.findByRole("link", {
      name: "View profile for Aarav Sharma",
    })).toBeTruthy()
    expect(recruiter.searchCandidates).toHaveBeenCalledWith(
      {},
      expect.objectContaining({ jobId: "7" }),
    )
  })

  it("explains the no-posting state without inventing a job context", async () => {
    recruiter.listJobPostings.mockResolvedValue([])
    renderDirectory()

    expect(await screen.findByText("0 candidates found")).toBeTruthy()
    expect(screen.getByText(/Create a job posting to open candidate profiles/)).toBeTruthy()
    expect(screen.getByText(/You have no postings yet/)).toBeTruthy()
    expect(screen.getByRole("combobox", { name: "Review against job" }).disabled).toBe(true)
    expect(screen.queryByRole("link", { name: /View profile for/ })).toBeNull()
    expect(recruiter.searchCandidates).not.toHaveBeenCalled()
  })

  it("disables identity-based filters for blind postings", async () => {
    recruiter.listJobPostings.mockResolvedValue([makeJob({ is_blind: true })])
    renderDirectory()

    await screen.findByText("Hidden candidate")
    expect(screen.getByLabelText("Search").disabled).toBe(true)
    expect(screen.getByLabelText("Location").disabled).toBe(true)
    expect(screen.getByLabelText("Experience level").disabled).toBe(true)
    expect(screen.getByLabelText("Preferred domain").disabled).toBe(true)
    expect(screen.getByLabelText("Skill").disabled).toBe(false)
  })

  it("shows a retryable search failure and then results", async () => {
    recruiter.searchCandidates
      .mockRejectedValueOnce(new recruiter.RecruiterApiError(500, "Search unavailable."))
      .mockResolvedValueOnce([makeCandidateSummary()])
    renderDirectory()

    expect(await screen.findByText("We couldn't search candidates.")).toBeTruthy()
    expect(screen.getByText("Search unavailable.")).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))

    expect(await screen.findByText("Aarav Sharma")).toBeTruthy()
    expect(recruiter.searchCandidates).toHaveBeenCalledTimes(2)
  })

  it("shows an honest empty result state", async () => {
    recruiter.searchCandidates.mockResolvedValue([])
    renderDirectory()

    expect(await screen.findByText("No candidates match these filters")).toBeTruthy()
    expect(screen.getByText("0 candidates found")).toBeTruthy()
  })

  it("shows candidate skills and resume state from the API", async () => {
    recruiter.searchCandidates.mockResolvedValue([
      makeCandidateSummary({ skills: ["Python", "FastAPI", "SQL"] }),
      makeCandidateSummary({
        user_id: 12,
        name: "Diya Patel",
        skills: [],
        resume_count: 0,
        latest_resume_id: null,
      }),
    ])
    renderDirectory()

    expect(await screen.findByText("Python")).toBeTruthy()
    expect(screen.getByText("FastAPI")).toBeTruthy()
    expect(screen.getByText("No approved resume submitted")).toBeTruthy()
    expect(screen.getByText(/No skills found in the submitted resume/)).toBeTruthy()
  })
})
