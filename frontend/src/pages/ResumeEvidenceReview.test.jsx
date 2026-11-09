import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import ResumeEvidenceReview from "./ResumeEvidenceReview"
import * as api from "../services/api"

vi.mock("../services/api", () => ({
  getResumeEvidence: vi.fn(),
  retryResumeEvidenceExtraction: vi.fn(),
  reviewResumeFact: vi.fn(),
  resolveResumeConflict: vi.fn(),
}))

const fact = {
  id: 31, source_resume_id: 7, category: "skill", field_name: "skill_or_technology",
  extracted_value: "Python", effective_value: "Python", page_number: 2,
  evidence_excerpt: "Used Python to build services.", extraction_status: "detected",
  confidence: null, review_status: "unreviewed", revision: 1,
}
const conflict = {
  id: 44, source_resume_id: 7, conflict_type: "profile_resume_difference",
  title: "Profile and resume values differ", resolution_status: "unresolved", revision: 1,
  competing_values: [
    { source: "candidate_profile", label: "Profile headline", value: "Staff Engineer" },
    { source: "resume", label: "Resume job title", value: "Software Engineer", fact_ids: [31], page_number: 2, evidence_excerpt: "Software Engineer | Acme" },
  ],
}
const review = {
  resume_id: 7, filename: "resume.pdf", source_quality: "review_required",
  source_quality_message: "Pattern extraction is a starting point.",
  facts: [fact], conflicts: [conflict],
  review_status: { total_facts: 1, unreviewed_facts: 1, reviewed_facts: 0, total_conflicts: 1, unresolved_conflicts: 1, resolved_conflicts: 0, complete: false },
}

function renderPage() {
  return render(<MemoryRouter initialEntries={["/resume-evidence/7"]}><Routes>
    <Route path="/resume-evidence/:resumeId" element={<ResumeEvidenceReview />} />
  </Routes></MemoryRouter>)
}

beforeEach(() => {
  vi.resetAllMocks()
  api.getResumeEvidence.mockResolvedValue(review)
  api.retryResumeEvidenceExtraction.mockResolvedValue(review)
  api.reviewResumeFact.mockImplementation(async (_id, payload) => ({
    ...fact, review_status: payload.action === "correct" ? "corrected" : payload.action === "confirm" ? "confirmed" : payload.action === "reject" ? "rejected" : "uncertain",
    corrected_value: payload.corrected_value || null, effective_value: payload.corrected_value || fact.extracted_value, revision: 2,
  }))
  api.resolveResumeConflict.mockImplementation(async (_resumeId, _conflictId, payload) => ({
    ...conflict,
    resolution_status: payload.action === "leave_unresolved" ? "unresolved" : "resolved",
    resolution: { action: payload.action, selected_value_index: payload.selected_value_index, corrected_value: payload.corrected_value },
    revision: 2,
  }))
})

describe("Resume evidence review", () => {
  it("shows evidence and persists an explicit confirmation", async () => {
    renderPage()
    expect(await screen.findByRole("heading", { name: "Review extracted facts" })).toBeTruthy()
    expect(screen.getByText("0 of 1 facts reviewed · 1 still need review · 1 conflicts unresolved")).toBeTruthy()
    fireEvent.click(screen.getByText("Inspect source evidence"))
    expect(screen.getByText("Used Python to build services.")).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Confirm" }))
    await waitFor(() => expect(api.reviewResumeFact).toHaveBeenCalledWith(31, { action: "confirm", expected_revision: 1 }))
    expect(await screen.findByText("Your review decision was saved.")).toBeTruthy()
    expect(screen.getByText("Candidate confirmed")).toBeTruthy()
  })

  it("validates corrections before saving and persists the corrected value", async () => {
    renderPage()
    await screen.findByText("Python")
    fireEvent.click(screen.getByRole("button", { name: "Save correction" }))
    expect(screen.getByRole("alert").textContent).toMatch(/Enter a corrected value/)
    expect(api.reviewResumeFact).not.toHaveBeenCalled()
    fireEvent.change(screen.getByRole("textbox", { name: "Correct Skills and technologies fact" }), { target: { value: "Python 3" } })
    fireEvent.click(screen.getByRole("button", { name: "Save correction" }))
    await waitFor(() => expect(api.reviewResumeFact).toHaveBeenCalledWith(31, {
      action: "correct", expected_revision: 1, corrected_value: "Python 3",
    }))
    expect(await screen.findByText("Candidate corrected")).toBeTruthy()
  })

  it("lets the candidate choose a conflict value or leave it visibly unresolved", async () => {
    renderPage()
    expect(await screen.findByText("Staff Engineer")).toBeTruthy()
    fireEvent.click(screen.getAllByRole("button", { name: "Retain this value" })[0])
    await waitFor(() => expect(api.resolveResumeConflict).toHaveBeenCalledWith("7", 44, {
      action: "retain_value", expected_revision: 1, selected_value_index: 0,
    }))
    expect(await screen.findByText(/Source values were preserved/)).toBeTruthy()

  })

  it("records an explicit leave-unresolved review decision", async () => {
    renderPage()
    await screen.findByText("Staff Engineer")
    fireEvent.click(screen.getByRole("button", { name: "Leave unresolved" }))
    await waitFor(() => expect(api.resolveResumeConflict).toHaveBeenCalledWith("7", 44, {
      action: "leave_unresolved", expected_revision: 1,
    }))
    expect(await screen.findByText(/This conflict remains unresolved/)).toBeTruthy()
  })

  it("shows loading errors and recovers with retry", async () => {
    api.getResumeEvidence.mockRejectedValueOnce(new Error("Service unavailable"))
    renderPage()
    expect((await screen.findByRole("alert")).textContent).toContain("Service unavailable")
    fireEvent.click(screen.getByRole("button", { name: "Retry" }))
    expect(await screen.findByRole("heading", { name: "Review extracted facts" })).toBeTruthy()
    expect(api.getResumeEvidence).toHaveBeenCalledTimes(2)
  })
})
