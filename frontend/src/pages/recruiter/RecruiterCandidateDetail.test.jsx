import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"

import RecruiterCandidateDetail from "./RecruiterCandidateDetail"
import * as recruiter from "../../services/recruiterService"
import {
  makeCandidateDetail,
  makeJob,
  makeShortlistEntry,
} from "../../test/recruiterFixtures"

vi.mock("../../services/recruiterService", async (importOriginal) => ({
  ...await importOriginal(),
  getJobPosting: vi.fn(),
  getCandidateDetail: vi.fn(),
  listShortlist: vi.fn(),
  saveShortlistEntry: vi.fn(),
  removeShortlistEntry: vi.fn(),
}))

function renderDetail(path = "/recruiter/jobs/7/candidates/11") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route
          path="/recruiter/jobs/:jobId/candidates/:candidateId"
          element={<RecruiterCandidateDetail />}
        />
        <Route path="/recruiter/jobs/:jobId" element={<p>Workspace destination</p>} />
      </Routes>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  vi.resetAllMocks()
  recruiter.getJobPosting.mockResolvedValue(makeJob())
  recruiter.getCandidateDetail.mockResolvedValue(makeCandidateDetail())
  recruiter.listShortlist.mockResolvedValue([])
  vi.spyOn(window, "confirm").mockReturnValue(true)
})

describe("Recruiter candidate detail", () => {
  it("renders only the resume submitted for this job and omits account contact data", async () => {
    renderDetail()

    expect(await screen.findByRole("heading", { name: "Aarav Sharma" })).toBeTruthy()
    expect(screen.getByText(/Profile review · Senior Backend Engineer/)).toBeTruthy()
    expect(recruiter.getCandidateDetail).toHaveBeenCalledWith(
      "11",
      "7",
      expect.objectContaining({ signal: expect.any(AbortSignal) }),
    )
    expect(recruiter.listShortlist).toHaveBeenCalledWith(
      "7",
      expect.objectContaining({ signal: expect.any(AbortSignal) }),
    )

    expect(screen.getByText("I build reliable Python services.")).toBeTruthy()
    expect(screen.getByText("Built FastAPI services.")).toBeTruthy()
    expect(screen.getByText("Backend Engineer · Version 2")).toBeTruthy()
    expect(screen.getByText(/available only when the candidate grants consent for this job/)).toBeTruthy()
    expect(screen.queryByText("+91 90000 00000")).toBeNull()
    expect(screen.queryByRole("link", { name: "Open LinkedIn profile" })).toBeNull()
    expect(screen.queryByText("North University")).toBeNull()
    expect(screen.getByText("This candidate is not on the shortlist yet.")).toBeTruthy()
  })

  it("enforces blind hiring in the profile even if the response is not masked", async () => {
    recruiter.getJobPosting.mockResolvedValue(makeJob({ is_blind: true }))
    recruiter.getCandidateDetail.mockResolvedValue(makeCandidateDetail())
    renderDetail("/recruiter/jobs/7/candidates/7b0e4546-8a09-4e56-976e-7dc5f2e6480d")

    expect(await screen.findByRole("heading", { name: "Hidden candidate" })).toBeTruthy()
    expect(screen.queryByText("Aarav Sharma")).toBeNull()
    expect(screen.queryByText("+91 90000 00000")).toBeNull()
    expect(screen.queryByText("aarav-sharma-resume.pdf")).toBeNull()
    expect(screen.queryByText("Pune, Maharashtra, India")).toBeNull()
    expect(screen.queryByText("Location")).toBeNull()
    expect(screen.queryByRole("link", { name: "Open LinkedIn profile" })).toBeNull()
    expect(screen.queryByRole("link", { name: "Open GitHub profile" })).toBeNull()

    expect(screen.getByText(/Resume content is withheld during blind review/)).toBeTruthy()
    expect(screen.queryByText("I build reliable Python services.")).toBeNull()
    expect(screen.getAllByText(/Blind review/).length).toBeGreaterThan(0)
    // Job-relevant skills remain visible without exposing resume text.
    expect(screen.getAllByText("Python").length).toBeGreaterThan(0)
    expect(recruiter.getCandidateDetail).toHaveBeenCalledWith(
      "7b0e4546-8a09-4e56-976e-7dc5f2e6480d",
      "7",
      expect.any(Object),
    )
  })

  it("saves an existing review status and note together", async () => {
    recruiter.listShortlist.mockResolvedValue([makeShortlistEntry({
      status: "reviewed",
      note: "Existing note",
      updated_at: "2026-10-10T09:00:00Z",
    })])
    recruiter.saveShortlistEntry.mockResolvedValue(makeShortlistEntry({
      status: "shortlisted",
      note: "Evidence from the profile.",
      updated_at: "2026-10-20T10:00:00Z",
    }))
    renderDetail()

    expect(await screen.findByRole("heading", { name: "Aarav Sharma" })).toBeTruthy()
    expect((await screen.findAllByText("Reviewed")).length).toBeGreaterThan(0)
    expect(screen.getByLabelText("Review status").value).toBe("reviewed")
    expect(screen.getByLabelText("Review note").value).toBe("Existing note")

    fireEvent.change(screen.getByLabelText("Review status"), {
      target: { value: "shortlisted" },
    })
    fireEvent.change(screen.getByLabelText("Review note"), {
      target: { value: "  Evidence from the profile.  " },
    })
    fireEvent.click(screen.getByRole("button", { name: "Save review" }))

    await waitFor(() => expect(recruiter.saveShortlistEntry).toHaveBeenCalledWith(
      "7",
      "11",
      { status: "shortlisted", note: "Evidence from the profile." },
    ))
    expect(await screen.findByText("Review saved.")).toBeTruthy()
    expect((await screen.findAllByText("Shortlisted")).length).toBeGreaterThan(0)
    expect(screen.getByLabelText("Review note").value).toBe("Evidence from the profile.")
  })

  it("creates a shortlist entry with an explicit new status and note", async () => {
    recruiter.saveShortlistEntry.mockResolvedValue(makeShortlistEntry({
      status: "reviewed",
      note: "Follow up",
      updated_at: "2026-10-20T10:00:00Z",
    }))
    renderDetail()

    await screen.findByRole("heading", { name: "Aarav Sharma" })
    fireEvent.change(await screen.findByLabelText("Review status"), {
      target: { value: "reviewed" },
    })
    fireEvent.change(screen.getByLabelText("Review note"), {
      target: { value: "Follow up" },
    })
    fireEvent.click(screen.getByRole("button", { name: "Add to shortlist" }))

    await waitFor(() => expect(recruiter.saveShortlistEntry).toHaveBeenCalledWith(
      "7",
      "11",
      { status: "reviewed", note: "Follow up" },
    ))
    expect(await screen.findByText("Candidate added to the shortlist.")).toBeTruthy()
    expect((await screen.findAllByText("Reviewed")).length).toBeGreaterThan(0)
  })

  it("validates an oversized note locally without overwriting the server value", async () => {
    recruiter.listShortlist.mockResolvedValue([makeShortlistEntry({ note: "Keep me" })])
    renderDetail()
    await screen.findByLabelText("Review note")

    fireEvent.change(screen.getByLabelText("Review note"), {
      target: { value: "x".repeat(2001) },
    })
    fireEvent.click(screen.getByRole("button", { name: "Save review" }))

    expect(await screen.findByText(
      "A review note cannot be longer than 2000 characters.",
    )).toBeTruthy()
    expect(recruiter.saveShortlistEntry).not.toHaveBeenCalled()
  })

  it("removes a shortlist entry after confirmation", async () => {
    recruiter.listShortlist.mockResolvedValue([makeShortlistEntry()])
    recruiter.removeShortlistEntry.mockResolvedValue(null)
    renderDetail()

    fireEvent.click(await screen.findByRole("button", {
      name: "Remove from shortlist",
    }))

    await waitFor(() => expect(recruiter.removeShortlistEntry).toHaveBeenCalledWith("7", "11"))
    expect(window.confirm).toHaveBeenCalledTimes(1)
    expect(await screen.findByText("Candidate removed from the shortlist.")).toBeTruthy()
    expect(screen.getByText("This candidate is not on the shortlist yet.")).toBeTruthy()
  })

  it("disables review controls when the shortlist state cannot be read, then recovers", async () => {
    recruiter.listShortlist
      .mockRejectedValueOnce(new recruiter.RecruiterApiError(500, "Shortlist unavailable."))
      .mockResolvedValueOnce([makeShortlistEntry({ status: "reviewed" })])
    renderDetail()

    expect(await screen.findByText("Shortlist unavailable")).toBeTruthy()
    expect(screen.getByText("Shortlist unavailable.")).toBeTruthy()
    expect(screen.queryByRole("button", { name: "Add to shortlist" })).toBeNull()
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))

    expect(await screen.findByLabelText("Review status")).toBeTruthy()
    expect(screen.getByLabelText("Review status").value).toBe("reviewed")
  })

  it("shows a retryable error when the job-scoped detail request fails", async () => {
    recruiter.getCandidateDetail
      .mockRejectedValueOnce(new recruiter.RecruiterApiError(404, "Candidate not found."))
      .mockResolvedValueOnce(makeCandidateDetail())
    renderDetail()

    expect(await screen.findByText("We couldn't load this candidate profile")).toBeTruthy()
    expect(screen.getByText("Candidate not found.")).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))

    expect(await screen.findByRole("heading", { name: "Aarav Sharma" })).toBeTruthy()
  })

  it("does not render account contact data from candidate profile responses", async () => {
    recruiter.getCandidateDetail.mockResolvedValue(makeCandidateDetail({
      phone: null,
      linkedin_url: null,
      portfolio_url: null,
      github_url: null,
      current_city: null,
      current_state: null,
      current_country: null,
    }))
    renderDetail()

    await screen.findByRole("heading", { name: "Aarav Sharma" })
    expect(screen.getByText(/available only when the candidate grants consent for this job/)).toBeTruthy()
    expect(screen.queryByText("Not provided")).toBeNull()
    expect(screen.queryByRole("link", { name: "Open LinkedIn profile" })).toBeNull()
  })

  it("renders only the profile fields covered by explicit job-scoped consent", async () => {
    recruiter.getCandidateDetail.mockResolvedValue(makeCandidateDetail({
      profile_sharing_enabled: true,
      phone: "+91 90000 00000",
      linkedin_url: "https://linkedin.example.test/aarav",
      professional_summary: "Profile details shared for this application.",
      current_city: "Pune",
    }))
    renderDetail()

    expect(await screen.findByText("Shared by the candidate for this job.")).toBeTruthy()
    expect(screen.getByText("Phone: +91 90000 00000")).toBeTruthy()
    expect(screen.getByRole("link", { name: "https://linkedin.example.test/aarav" })).toBeTruthy()
    expect(screen.getByText("Profile details shared for this application.")).toBeTruthy()
    expect(screen.getByText("Location: Pune")).toBeTruthy()
  })
})
