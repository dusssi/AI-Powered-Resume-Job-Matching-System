import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"

import ApplicationsPage from "./ApplicationsPage"
import * as api from "../services/api"

vi.mock("../services/api", async (importOriginal) => ({
  ...await importOriginal(),
  archiveCandidateApplication: vi.fn(),
  getCandidateApplications: vi.fn(),
  updateCandidateProfileConsent: vi.fn(),
  updateCandidateApplication: vi.fn(),
}))

const application = {
  id: 8,
  user_id: 3,
  resume_version_id: 12,
  job_posting_id: 5,
  external_job_id: null,
  job_title: "Platform Engineer",
  job_company: "Northstar Labs",
  job_url: null,
  status: "applied",
  notes: "Sent recruiter a portfolio.",
  follow_up_at: "2026-11-14T10:30:00Z",
  archived_at: null,
  submitted_at: "2026-11-01T10:00:00Z",
  last_activity_at: "2026-11-03T10:00:00Z",
  updated_at: "2026-11-03T10:00:00Z",
  profile_sharing_enabled: false,
  status_history: [{ status: "saved", changed_at: "2026-10-30T10:00:00Z" }, { status: "applied", changed_at: "2026-11-01T10:00:00Z" }],
}

function renderPage() {
  return render(<MemoryRouter><ApplicationsPage /></MemoryRouter>)
}

beforeEach(() => {
  vi.resetAllMocks()
  api.getCandidateApplications.mockResolvedValue([application])
  api.updateCandidateApplication.mockImplementation(async (_id, updates) => ({ ...application, ...updates }))
  api.updateCandidateProfileConsent.mockImplementation(async (_id, enabled) => ({
    application_id: application.id,
    job_posting_id: application.job_posting_id,
    enabled,
    updated_at: "2026-11-09T10:00:00Z",
  }))
  api.archiveCandidateApplication.mockResolvedValue({ ...application, archived_at: "2026-11-04T10:00:00Z" })
})

describe("ApplicationsPage", () => {
  it("renders the table from persisted application records", async () => {
    renderPage()
    const table = await screen.findByRole("table")
    expect(within(table).getByText("Northstar Labs")).toBeTruthy()
    expect(within(table).getByText("Platform Engineer")).toBeTruthy()
    expect(within(table).getByText("v12")).toBeTruthy()
    expect(api.getCandidateApplications).toHaveBeenCalled()
  })

  it("renders an empty state when the candidate has no applications", async () => {
    api.getCandidateApplications.mockResolvedValueOnce([])
    renderPage()
    expect(await screen.findByText(/No applications yet/)).toBeTruthy()
  })

  it("shows loading and restores a backend-confirmed status after remount", async () => {
    let persisted = { ...application }
    let resolveList
    api.getCandidateApplications.mockImplementationOnce(() => new Promise((resolve) => { resolveList = resolve }))
    const first = renderPage()
    expect(screen.getByRole("status").textContent).toContain("Loading applications")
    resolveList([persisted])
    await screen.findByText("Northstar Labs")
    api.updateCandidateApplication.mockImplementationOnce(async (_id, updates) => {
      persisted = { ...persisted, ...updates }
      return persisted
    })
    fireEvent.change(screen.getByLabelText("Change Platform Engineer status"), { target: { value: "interview" } })
    await waitFor(() => expect(screen.getByLabelText("Change Platform Engineer status").value).toBe("interview"))
    api.getCandidateApplications.mockResolvedValue([persisted])
    first.unmount()
    renderPage()
    expect((await screen.findByLabelText("Change Platform Engineer status")).value).toBe("interview")
  })

  it("combines search and status filters", async () => {
    renderPage()
    await screen.findByText("Northstar Labs")
    fireEvent.change(screen.getByLabelText("Search applications"), { target: { value: "Northstar" } })
    fireEvent.change(screen.getByLabelText("Status"), { target: { value: "applied" } })
    await waitFor(() => expect(api.getCandidateApplications).toHaveBeenLastCalledWith({ q: "Northstar", status: "applied", includeArchived: false }))
    expect(screen.getByText("Platform Engineer")).toBeTruthy()
  })

  it("persists Kanban drag status changes and keeps the record when an update fails", async () => {
    renderPage()
    await screen.findByText("Northstar Labs")
    fireEvent.click(screen.getByRole("button", { name: "Kanban" }))
    const card = screen.getByText("Platform Engineer").closest("div[draggable='true']")
    fireEvent.dragStart(card)
    fireEvent.drop(screen.getByLabelText("Interview applications"))
    await waitFor(() => expect(api.updateCandidateApplication).toHaveBeenCalledWith(8, { status: "interview" }))

    api.updateCandidateApplication.mockRejectedValueOnce(new Error("Status update failed"))
    fireEvent.change(screen.getByLabelText("Change Platform Engineer status"), { target: { value: "offer" } })
    expect((await screen.findByRole("alert")).textContent).toContain("Status update failed")
    expect(screen.getByLabelText("Change Platform Engineer status").value).toBe("interview")
  })

  it("saves notes and follow-up dates and displays loading/error retry states", async () => {
    renderPage()
    await screen.findByText("Northstar Labs")
    fireEvent.click(screen.getByRole("button", { name: "Details" }))
    fireEvent.change(screen.getByLabelText("Notes"), { target: { value: "Call after interview." } })
    fireEvent.change(screen.getByLabelText("Next follow-up"), { target: { value: "2026-11-20" } })
    fireEvent.click(screen.getByRole("button", { name: "Save details" }))
    await waitFor(() => expect(api.updateCandidateApplication).toHaveBeenCalledWith(8, expect.objectContaining({ notes: "Call after interview.", follow_up_at: expect.any(String) })))

    api.getCandidateApplications.mockRejectedValueOnce(new Error("Network unavailable"))
    fireEvent.change(screen.getByLabelText("Search applications"), { target: { value: "retry" } })
    expect((await screen.findByRole("alert")).textContent).toContain("Network unavailable")
    fireEvent.click(screen.getByRole("button", { name: "Retry" }))
    await waitFor(() => expect(api.getCandidateApplications).toHaveBeenLastCalledWith({ q: "retry", status: undefined, includeArchived: false }))
  })

  it("traps keyboard focus in the details dialog and restores focus after Escape", async () => {
    renderPage()
    await screen.findByText("Northstar Labs")

    const detailsButton = screen.getByRole("button", { name: "Details" })
    detailsButton.focus()
    fireEvent.click(detailsButton)

    const dialog = screen.getByRole("dialog", { name: "Platform Engineer" })
    const closeButton = within(dialog).getByRole("button", { name: "Close application details" })
    const saveButton = within(dialog).getByRole("button", { name: "Save details" })

    await waitFor(() => expect(document.activeElement).toBe(closeButton))
    fireEvent.keyDown(document, { key: "Tab", shiftKey: true })
    expect(document.activeElement).toBe(saveButton)
    fireEvent.keyDown(document, { key: "Tab" })
    expect(document.activeElement).toBe(closeButton)

    fireEvent.keyDown(document, { key: "Escape" })
    expect(screen.queryByRole("dialog")).toBeNull()
    expect(document.activeElement).toBe(detailsButton)
  })

  it("lets candidates grant and revoke profile sharing per application", async () => {
    renderPage()
    await screen.findByText("Northstar Labs")
    fireEvent.click(screen.getByRole("button", { name: "Details" }))

    expect(screen.getByText("Profile sharing is off.")).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Allow profile sharing" }))
    await waitFor(() => expect(api.updateCandidateProfileConsent).toHaveBeenCalledWith(8, true))
    expect(await screen.findByText("Profile sharing is on for this application.")).toBeTruthy()

    fireEvent.click(screen.getByRole("button", { name: "Revoke profile sharing" }))
    await waitFor(() => expect(api.updateCandidateProfileConsent).toHaveBeenLastCalledWith(8, false))
    expect(await screen.findByText("Profile sharing is off.")).toBeTruthy()
  })
})
