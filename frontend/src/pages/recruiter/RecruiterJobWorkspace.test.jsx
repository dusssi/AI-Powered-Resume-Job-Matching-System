import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"

import RecruiterJobWorkspace from "./RecruiterJobWorkspace"
import * as recruiter from "../../services/recruiterService"
import * as api from "../../services/api"
import {
  makeJob,
  makeRankedCandidate,
  makeRanking,
  makeShortlistEntry,
} from "../../test/recruiterFixtures"

vi.mock("../../services/recruiterService", async (importOriginal) => ({
  ...await importOriginal(),
  getJobPosting: vi.fn(),
  getRankedCandidates: vi.fn(),
  listShortlist: vi.fn(),
  saveShortlistEntry: vi.fn(),
  removeShortlistEntry: vi.fn(),
}))
vi.mock("../../services/api", async (importOriginal) => ({
  ...await importOriginal(),
  listRecruiterApplications: vi.fn(),
  updateRecruiterApplication: vi.fn(),
}))

function renderWorkspace(path = "/recruiter/jobs/7") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/recruiter/jobs/:jobId" element={<RecruiterJobWorkspace />} />
        <Route path="/recruiter" element={<p>Dashboard destination</p>} />
        <Route path="/recruiter/candidates" element={<p>Directory destination</p>} />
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
  recruiter.getJobPosting.mockResolvedValue(makeJob())
  recruiter.getRankedCandidates.mockResolvedValue(makeRanking())
  recruiter.listShortlist.mockResolvedValue([makeShortlistEntry()])
  api.listRecruiterApplications.mockResolvedValue([])
  vi.spyOn(window, "confirm").mockReturnValue(true)
})

describe("Recruiter job workspace", () => {
  it("renders the server's rank order, scores and explanation without re-ranking", async () => {
    const lower = makeRankedCandidate({
      user_id: 12,
      name: "Diya Patel",
      headline: "Data analyst",
      match_score: 0.52,
      semantic_score: 0.6,
      skill_match: 0.33,
      current_location: "Mumbai, India",
      shortlist_status: "reviewed",
      explanation: "1 of 3 detected job skills match the candidate's demonstrated skills (python).",
    })
    const higher = makeRankedCandidate()
    // Deliberately not sorted by score: the UI must preserve the server
    // array order rather than re-computing or re-sorting anything.
    recruiter.getRankedCandidates.mockResolvedValue(
      makeRanking([lower, higher], { candidate_count: 2 }),
    )

    renderWorkspace()

    expect(await screen.findByRole("heading", { name: "Senior Backend Engineer" })).toBeTruthy()
    const candidateHeadings = screen.getAllByRole("heading", { level: 3 })
    expect(candidateHeadings.map((heading) => heading.textContent)).toEqual([
      "Diya Patel",
      "Aarav Sharma",
    ])
    expect(screen.getByLabelText("Rank 1")).toBeTruthy()
    expect(screen.getByLabelText("Rank 2")).toBeTruthy()

    // Match score and both server components are shown verbatim-as-percent.
    expect(screen.getByText("52%")).toBeTruthy()
    expect(screen.getByText("87%")).toBeTruthy()
    expect(screen.getByText("60%")).toBeTruthy()
    expect(screen.getByText("33%")).toBeTruthy()
    expect(screen.getByText("90%")).toBeTruthy()
    expect(screen.getByText("80%")).toBeTruthy()
    expect(screen.getAllByText(/70% weight/).length).toBe(2)
    expect(screen.getAllByText(/30% weight/).length).toBe(2)
    expect(screen.getByText(/Match score = 70% semantic similarity \+ 30% skill compatibility/)).toBeTruthy()

    expect(screen.getByText(/1 of 3 detected job skills/)).toBeTruthy()
    expect(screen.getAllByText("python").length).toBeGreaterThan(0)
    expect(screen.getAllByText("postgresql").length).toBeGreaterThan(0)

    const links = screen.getAllByRole("link", { name: "View full profile" })
    expect(links[0].getAttribute("href")).toBe("/recruiter/jobs/7/candidates/12")
    expect(recruiter.getRankedCandidates).toHaveBeenCalledWith(
      "7",
      expect.objectContaining({ signal: expect.any(AbortSignal) }),
    )
    expect(recruiter.listShortlist).not.toHaveBeenCalled()
  })

  it("masks names and locations for a blind posting even if a response regresses", async () => {
    recruiter.getJobPosting.mockResolvedValue(makeJob({ is_blind: true }))
    recruiter.getRankedCandidates.mockResolvedValue(makeRanking(
      [makeRankedCandidate({
        user_id: null,
        candidate_ref: "7b0e4546-8a09-4e56-976e-7dc5f2e6480d",
        resume_id: null,
        name: "Hidden candidate",
        current_location: null,
      })],
      { is_blind: true, candidate_count: 1 },
    ))

    renderWorkspace()

    const region = await screen.findByRole("region", { name: "Ranked candidates" })
    expect(within(region).getByText("Hidden candidate")).toBeTruthy()
    expect(within(region).queryByText("Aarav Sharma")).toBeNull()
    expect(within(region).queryByText(/Pune/)).toBeNull()
    expect(within(region).getByText(/Location hidden during blind review/)).toBeTruthy()
    expect(within(region).getByRole("link", { name: "View full profile" }).getAttribute("href"))
      .toBe("/recruiter/jobs/7/candidates/7b0e4546-8a09-4e56-976e-7dc5f2e6480d")
    expect(screen.getByText(/Blind review is on/)).toBeTruthy()
    expect(screen.getAllByText("Blind review").length).toBeGreaterThan(0)
  })

  it("adds a ranked candidate to the shortlist with the initial new status", async () => {
    recruiter.getRankedCandidates.mockResolvedValue(makeRanking([
      makeRankedCandidate(),
      makeRankedCandidate({
        user_id: 12,
        name: "Diya Patel",
      }),
    ]))
    recruiter.saveShortlistEntry.mockResolvedValue(makeShortlistEntry({
      status: "new",
      updated_at: "2026-10-20T10:00:00Z",
    }))

    renderWorkspace()
    fireEvent.click(await screen.findByRole("button", {
      name: "Add Aarav Sharma to the shortlist",
    }))

    await waitFor(() => expect(recruiter.saveShortlistEntry).toHaveBeenCalledWith(
      7,
      11,
      { status: "new", note: null },
    ))
    expect(await screen.findByText(/was added to the shortlist with status "New"/)).toBeTruthy()
    expect(await screen.findByRole("link", { name: "Update review" })).toBeTruthy()
    expect(screen.getByText("New")).toBeTruthy()
  })

  it("saves status updates with the existing note, then persists an edited note", async () => {
    recruiter.listShortlist.mockResolvedValue([makeShortlistEntry({
      status: "new",
      note: "Existing note",
      updated_at: "2026-10-10T09:00:00Z",
    })])
    recruiter.saveShortlistEntry
      .mockResolvedValueOnce(makeShortlistEntry({
        status: "shortlisted",
        note: "Existing note",
        updated_at: "2026-10-20T10:00:00Z",
      }))
      .mockResolvedValueOnce(makeShortlistEntry({
        status: "shortlisted",
        note: "Evidence from the profile.",
        updated_at: "2026-10-20T10:05:00Z",
      }))

    renderWorkspace("/recruiter/jobs/7?tab=shortlist")

    const select = await screen.findByLabelText("Review status for Aarav Sharma")
    fireEvent.change(select, { target: { value: "shortlisted" } })
    fireEvent.click(screen.getByRole("button", { name: "Save review" }))

    await waitFor(() => expect(recruiter.saveShortlistEntry).toHaveBeenNthCalledWith(
      1,
      7,
      11,
      { status: "shortlisted", note: "Existing note" },
    ))
    expect(await screen.findByText("Review saved.")).toBeTruthy()

    const note = await screen.findByLabelText("Review note for Aarav Sharma")
    expect(note.value).toBe("Existing note")
    fireEvent.change(note, { target: { value: "  Evidence from the profile.  " } })
    fireEvent.click(screen.getByRole("button", { name: "Save review" }))

    await waitFor(() => expect(recruiter.saveShortlistEntry).toHaveBeenNthCalledWith(
      2,
      7,
      11,
      { status: "shortlisted", note: "Evidence from the profile." },
    ))
    expect(await screen.findByLabelText("Review note for Aarav Sharma")).toHaveProperty(
      "value",
      "Evidence from the profile.",
    )
  })

  it("masks shortlist names for a blind posting even if a row leaks one", async () => {
    recruiter.getJobPosting.mockResolvedValue(makeJob({ is_blind: true }))
    recruiter.listShortlist.mockResolvedValue([makeShortlistEntry({
      candidate_user_id: null,
      candidate_ref: "7b0e4546-8a09-4e56-976e-7dc5f2e6480d",
      candidate_name: "Aarav Sharma",
    })])
    renderWorkspace("/recruiter/jobs/7?tab=shortlist")

    expect(await screen.findByText("Hidden candidate")).toBeTruthy()
    expect(screen.queryByText("Aarav Sharma")).toBeNull()
    expect(screen.getByLabelText("Review status for Hidden candidate")).toBeTruthy()
    expect(screen.getAllByText("Blind review").length).toBeGreaterThan(1)
  })

  it("removes a shortlist entry after confirmation and returns to the empty state", async () => {
    recruiter.removeShortlistEntry.mockResolvedValue(null)
    renderWorkspace("/recruiter/jobs/7?tab=shortlist")

    fireEvent.click(await screen.findByRole("button", {
      name: "Remove Aarav Sharma from the shortlist",
    }))

    await waitFor(() => expect(recruiter.removeShortlistEntry).toHaveBeenCalledWith(7, 11))
    expect(await screen.findByText("No candidates shortlisted")).toBeTruthy()
    expect(window.confirm).toHaveBeenCalledTimes(1)
  })

  it("does not remove when confirmation is cancelled", async () => {
    window.confirm.mockReturnValue(false)
    renderWorkspace("/recruiter/jobs/7?tab=shortlist")
    await screen.findByLabelText("Review status for Aarav Sharma")

    fireEvent.click(screen.getByRole("button", {
      name: "Remove Aarav Sharma from the shortlist",
    }))

    expect(recruiter.removeShortlistEntry).not.toHaveBeenCalled()
    expect(screen.getByLabelText("Review status for Aarav Sharma")).toBeTruthy()
  })

  it("shows the empty shortlist state with a route back to ranked candidates", async () => {
    recruiter.listShortlist.mockResolvedValue([])
    renderWorkspace("/recruiter/jobs/7?tab=shortlist")

    expect(await screen.findByText("No candidates shortlisted")).toBeTruthy()
    const link = screen.getByRole("link", { name: "Review ranked candidates" })
    expect(link.getAttribute("href")).toBe("/recruiter/jobs/7?tab=ranked")
  })

  it("retries a failed shortlist read without hiding the job", async () => {
    recruiter.listShortlist
      .mockRejectedValueOnce(new recruiter.RecruiterApiError(500, "Shortlist storage unavailable."))
      .mockResolvedValueOnce([makeShortlistEntry()])
    renderWorkspace("/recruiter/jobs/7?tab=shortlist")

    expect(await screen.findByText("We couldn't load the shortlist")).toBeTruthy()
    expect(screen.getByText("Shortlist storage unavailable.")).toBeTruthy()
    expect(screen.getByRole("heading", { name: "Senior Backend Engineer" })).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))

    expect(await screen.findByLabelText("Review status for Aarav Sharma")).toBeTruthy()
    expect(recruiter.listShortlist).toHaveBeenCalledTimes(2)
  })

  it("shows a retryable page error when the job cannot load", async () => {
    recruiter.getJobPosting
      .mockRejectedValueOnce(new recruiter.RecruiterApiError(404, "Job posting not found."))
      .mockResolvedValueOnce(makeJob())
    renderWorkspace()

    expect(await screen.findByText("We couldn't load this job")).toBeTruthy()
    expect(screen.getByText("Job posting not found.")).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))

    expect(await screen.findByRole("heading", { name: "Senior Backend Engineer" })).toBeTruthy()
  })

  it("shows an honest empty ranking state", async () => {
    recruiter.getRankedCandidates.mockResolvedValue(makeRanking([], { candidate_count: 0 }))
    renderWorkspace()

    expect(await screen.findByText("No candidates to rank yet")).toBeTruthy()
    expect(screen.getByText(/does not invent or seed candidates/)).toBeTruthy()
    expect(screen.getByRole("link", { name: "Open the candidate directory" })).toBeTruthy()
  })

  it("shows consent state and links applications to their job-scoped candidate detail", async () => {
    api.listRecruiterApplications.mockResolvedValue([{
      id: 20,
      user_id: 11,
      candidate_ref: null,
      candidate_name: "Aarav Sharma",
      candidate_email: null,
      status: "applied",
      submitted_at: "2026-11-08T10:00:00Z",
      profile_sharing_enabled: true,
      approved_resume: { version_number: 2, content: { sections: [] } },
    }])
    renderWorkspace("/recruiter/jobs/7?tab=applications")

    expect(await screen.findByText("Candidate shared profile details for this job")).toBeTruthy()
    expect(recruiter.getRankedCandidates).not.toHaveBeenCalled()
    const link = screen.getByRole("link", { name: "Candidate details" })
    expect(link.getAttribute("href")).toBe("/recruiter/jobs/7/candidates/11")
    fireEvent.click(link)
    expect(await screen.findByText("Detail destination")).toBeTruthy()
  })

  it("uses only the blind reference for application detail links", async () => {
    api.listRecruiterApplications.mockResolvedValue([{
      id: 21,
      user_id: null,
      candidate_ref: "blind-application-reference",
      candidate_name: "Anonymous Candidate",
      candidate_email: null,
      status: "applied",
      submitted_at: "2026-11-08T10:00:00Z",
      profile_sharing_enabled: false,
      approved_resume: { version_number: 1, content: { redacted: true, message: "Withheld" } },
    }])
    recruiter.getJobPosting.mockResolvedValue(makeJob({ is_blind: true }))
    renderWorkspace("/recruiter/jobs/7?tab=applications")

    const link = await screen.findByRole("link", { name: "Candidate details" })
    expect(link.getAttribute("href")).toBe("/recruiter/jobs/7/candidates/blind-application-reference")
    expect(screen.queryByText("Candidate shared profile details for this job")).toBeNull()
  })
})
