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
  it("renders the job-scoped profile with real contact links and sections", async () => {
    renderDetail()

    expect(await screen.findByRole("heading", { name: "Aarav Sharma" })).toBeTruthy()
    expect(screen.getByText(/Backend engineer · Mid level · 4.5 years/)).toBeTruthy()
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
    expect(screen.getByText("+91 90000 00000")).toBeTruthy()
    expect(screen.getByRole("link", { name: "Open LinkedIn profile" }).getAttribute("href"))
      .toBe("https://linkedin.com/in/aarav")
    expect(screen.getByRole("link", { name: "Open GitHub profile" }).getAttribute("href"))
      .toBe("https://github.com/aarav")
    expect(screen.getByRole("link", { name: "Open project" }).getAttribute("href"))
      .toBe("https://example.test/search")
    expect(screen.getByRole("link", { name: "Verify credential" }).getAttribute("href"))
      .toBe("https://example.test/credential")

    expect(screen.getByText("North University")).toBeTruthy()
    expect(screen.getByRole("heading", { name: /Backend Engineer/ })).toBeTruthy()
    expect(screen.getByText("Search Tool")).toBeTruthy()
    expect(screen.getByText("Cloud Certified")).toBeTruthy()
    expect(screen.getByText("aarav-sharma-resume.pdf")).toBeTruthy()
    expect(screen.getByText(/Detected skills: Python, FastAPI/)).toBeTruthy()
    expect(screen.getByText("This candidate is not on the shortlist yet.")).toBeTruthy()
  })

  it("enforces blind hiring in the profile even if the response is not masked", async () => {
    recruiter.getJobPosting.mockResolvedValue(makeJob({ is_blind: true }))
    recruiter.getCandidateDetail.mockResolvedValue(makeCandidateDetail())
    renderDetail()

    expect(await screen.findByRole("heading", { name: "Hidden candidate" })).toBeTruthy()
    expect(screen.queryByText("Aarav Sharma")).toBeNull()
    expect(screen.queryByText("+91 90000 00000")).toBeNull()
    expect(screen.queryByText("aarav-sharma-resume.pdf")).toBeNull()
    expect(screen.queryByText("Pune, Maharashtra, India")).toBeNull()
    expect(screen.queryByText("Location")).toBeNull()
    expect(screen.queryByRole("link", { name: "Open LinkedIn profile" })).toBeNull()
    expect(screen.queryByRole("link", { name: "Open GitHub profile" })).toBeNull()

    expect(screen.getByText(/Contact details, location and profile links are hidden/)).toBeTruthy()
    expect(screen.getByText("Resume on file")).toBeTruthy()
    expect(screen.getByText(/The filename and raw resume text are withheld/)).toBeTruthy()
    expect(screen.getAllByText(/Blind review/).length).toBeGreaterThan(0)
    // Job-relevant skills and the summary remain visible in blind mode.
    expect(screen.getByText("I build reliable Python services.")).toBeTruthy()
    expect(screen.getAllByText("Python").length).toBeGreaterThan(0)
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

  it("shows Not provided instead of fabricating missing contact data", async () => {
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
    expect(screen.getAllByText("Not provided").length).toBeGreaterThanOrEqual(5)
    expect(screen.queryByRole("link", { name: "Open LinkedIn profile" })).toBeNull()
  })
})
