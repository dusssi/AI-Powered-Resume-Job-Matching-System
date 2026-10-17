import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import CandidateProfile from "./CandidateProfile"
import * as api from "../services/profileService"
import { makeProfile, options } from "../test/profileFixtures"

vi.mock("../services/profileService", async (importOriginal) => ({
  ...await importOriginal(),
  getProfileOptions: vi.fn(), getProfile: vi.fn(), getProfileResumes: vi.fn(),
  getSkillSuggestions: vi.fn(), confirmResumeSkills: vi.fn(),
  createSkill: vi.fn(), updateSkill: vi.fn(), deleteSkill: vi.fn(),
}))

function renderPage() {
  return render(<MemoryRouter initialEntries={["/profile"]}>
    <Routes>
      <Route path="/profile" element={<CandidateProfile />} />
      <Route path="/login" element={<p>Login destination</p>} />
    </Routes>
  </MemoryRouter>)
}

const savedSkill = {
  id: 4, name: "Python", category: "technical", proficiency: null,
  source: "candidate", source_resume_id: null,
}
const resume = { resume_id: 9, filename: "candidate.pdf", skills: ["Docker"], uploaded_at: "2026-10-17T00:00:00Z" }
const suggestion = { name: "Docker", category: "technical", source: "resume", resume_id: 9 }

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.setItem("access_token", "test-jwt")
  api.getProfileOptions.mockResolvedValue(options)
  api.getProfile.mockResolvedValue(makeProfile())
  api.getProfileResumes.mockResolvedValue([])
  api.getSkillSuggestions.mockResolvedValue([])
  vi.spyOn(window, "confirm").mockReturnValue(true)
})

describe("profile skills", () => {
  it("requires a name and shows backend duplicate conflicts without changing stored rows", async () => {
    api.getProfile.mockResolvedValue(makeProfile({ skills: [savedSkill] }))
    api.createSkill.mockRejectedValueOnce(new api.ProfileApiError(409, "This skill already exists in your profile."))
    renderPage()
    const section = within(await screen.findByRole("region", { name: "Skills" }))
    fireEvent.click(section.getByRole("button", { name: "Add skill" }))
    expect(await section.findByText("Enter a skill name.")).toBeTruthy()
    expect(api.createSkill).not.toHaveBeenCalled()

    fireEvent.change(section.getByLabelText(/Skill name/), { target: { value: " python " } })
    fireEvent.click(section.getByRole("button", { name: "Add skill" }))
    await waitFor(() => expect(api.createSkill).toHaveBeenCalledWith({
      name: "python", category: "technical", proficiency: null,
    }))
    expect((await section.findAllByText("This skill already exists in your profile.")).length).toBeGreaterThan(0)
    expect(api.getProfile).toHaveBeenCalledTimes(1)
  })

  it("creates, minimally PATCHes, and deletes a manual skill without sending provenance", async () => {
    api.getProfile.mockResolvedValueOnce(makeProfile())
      .mockResolvedValueOnce(makeProfile({ skills: [savedSkill] }))
      .mockResolvedValueOnce(makeProfile({ skills: [{ ...savedSkill, name: "Python 3" }] }))
      .mockResolvedValueOnce(makeProfile())
    api.createSkill.mockResolvedValue(savedSkill)
    api.updateSkill.mockResolvedValue({ ...savedSkill, name: "Python 3" })
    api.deleteSkill.mockResolvedValue(null)
    renderPage()
    const section = within(await screen.findByRole("region", { name: "Skills" }))
    fireEvent.change(section.getByLabelText(/Skill name/), { target: { value: "Python" } })
    fireEvent.click(section.getByRole("button", { name: "Add skill" }))
    await waitFor(() => expect(api.createSkill).toHaveBeenCalledWith({
      name: "Python", category: "technical", proficiency: null,
    }))
    expect(api.createSkill.mock.calls[0][0]).not.toHaveProperty("source")
    fireEvent.click(await section.findByRole("button", { name: "Edit skill: Python" }))
    fireEvent.change(section.getByLabelText(/Skill name/), { target: { value: "Python 3" } })
    fireEvent.click(section.getByRole("button", { name: "Save skill" }))
    await waitFor(() => expect(api.updateSkill).toHaveBeenCalledWith(4, { name: "Python 3" }))
    fireEvent.click(await section.findByRole("button", { name: "Delete skill: Python 3" }))
    await waitFor(() => expect(api.deleteSkill).toHaveBeenCalledWith(4))
    expect(await section.findByText(/No skills saved yet/)).toBeTruthy()
  })

  it("shows a duplicate rename 409 and keeps the server-owned skill list", async () => {
    const other = { ...savedSkill, id: 5, name: "SQL", source: "resume_confirmed", source_resume_id: 9 }
    api.getProfile.mockResolvedValue(makeProfile({ skills: [savedSkill, other] }))
    api.updateSkill.mockRejectedValueOnce(new api.ProfileApiError(409, "This skill already exists in your profile."))
    renderPage()
    const section = within(await screen.findByRole("region", { name: "Skills" }))
    fireEvent.click(section.getByRole("button", { name: "Edit skill: SQL" }))
    fireEvent.change(section.getByLabelText(/Skill name/), { target: { value: " Python " } })
    fireEvent.click(section.getByRole("button", { name: "Save skill" }))
    await waitFor(() => expect(api.updateSkill).toHaveBeenCalledWith(5, { name: "Python" }))
    expect((await section.findAllByText("This skill already exists in your profile.")).length).toBeGreaterThan(0)
    expect(api.getProfile).toHaveBeenCalledTimes(1)
    expect(section.getByRole("button", { name: "Edit skill: SQL" })).toBeTruthy()
  })

  it("does not request suggestions until a profile exists", async () => {
    api.getProfile.mockRejectedValueOnce(new api.ProfileApiError(404, "Profile not found."))
    api.getProfileResumes.mockResolvedValue([resume])
    renderPage()
    fireEvent.change(await screen.findByLabelText("Select your resume"), { target: { value: "9" } })
    expect(screen.getByText(/create a profile before requesting suggestions/)).toBeTruthy()
    expect(api.getSkillSuggestions).not.toHaveBeenCalled()
    expect(api.confirmResumeSkills).not.toHaveBeenCalled()
  })

  it("keeps suggestions read-only until selection AND explicit confirmation", async () => {
    const confirmed = { ...savedSkill, id: 5, name: "Docker", source: "resume_confirmed", source_resume_id: 9 }
    api.getProfile.mockResolvedValueOnce(makeProfile())
      .mockResolvedValueOnce(makeProfile({ skills: [confirmed], completeness: { percent: 7, missing_sections: ["basics"] } }))
    api.getProfileResumes.mockResolvedValue([resume])
    api.getSkillSuggestions.mockResolvedValueOnce([suggestion]).mockResolvedValueOnce([])
    api.confirmResumeSkills.mockResolvedValue([confirmed])
    window.confirm.mockReturnValueOnce(false).mockReturnValueOnce(true)
    renderPage()

    const selector = await screen.findByRole("combobox", { name: "Select your resume" })
    expect(within(selector).getByRole("option", { name: "candidate.pdf · #9" })).toBeTruthy()
    fireEvent.change(selector, { target: { value: "9" } })
    expect(await screen.findByRole("checkbox", { name: "Docker" })).toBeTruthy()
    expect(api.getSkillSuggestions).toHaveBeenCalledWith("9")
    expect(api.confirmResumeSkills).not.toHaveBeenCalled()
    expect(api.createSkill).not.toHaveBeenCalled()

    fireEvent.click(screen.getByRole("checkbox", { name: "Docker" }))
    expect(api.confirmResumeSkills).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole("button", { name: "Confirm 1 selected skill" }))
    expect(api.confirmResumeSkills).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole("button", { name: "Confirm 1 selected skill" }))
    await waitFor(() => expect(api.confirmResumeSkills).toHaveBeenCalledWith({
      resume_id: 9, skills: ["Docker"], category: "technical",
    }))
    expect(api.confirmResumeSkills.mock.calls[0][0]).not.toHaveProperty("source")
    expect(await screen.findByText("7%")).toBeTruthy()
    expect(await screen.findByText(/No new skills to suggest from this resume/)).toBeTruthy()
  })

  it("shows a read failure with retry and never silently confirms", async () => {
    api.getProfileResumes.mockResolvedValue([resume])
    api.getSkillSuggestions.mockRejectedValueOnce(new api.ProfileApiError(0, "Unable to reach the server."))
      .mockResolvedValueOnce([suggestion])
    renderPage()
    fireEvent.change(await screen.findByLabelText("Select your resume"), { target: { value: "9" } })
    expect(await screen.findByText("Unable to reach the server.")).toBeTruthy()
    expect(api.confirmResumeSkills).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole("button", { name: "Retry suggestions" }))
    expect(await screen.findByRole("checkbox", { name: "Docker" })).toBeTruthy()
    expect(api.confirmResumeSkills).not.toHaveBeenCalled()
  })

  it("shows a stale resume 404 without treating suggestions as saved skills", async () => {
    api.getProfileResumes.mockResolvedValue([resume])
    api.getSkillSuggestions.mockRejectedValueOnce(new api.ProfileApiError(404, "Resume not found."))
    renderPage()
    fireEvent.change(await screen.findByLabelText("Select your resume"), { target: { value: "9" } })
    expect(await screen.findByText("Resume not found.")).toBeTruthy()
    expect(screen.getByRole("button", { name: "Retry suggestions" })).toBeTruthy()
    expect(api.confirmResumeSkills).not.toHaveBeenCalled()
  })

  it("treats a suggestions 401 as an expired session", async () => {
    api.getProfileResumes.mockResolvedValue([resume])
    api.getSkillSuggestions.mockRejectedValueOnce(new api.ProfileApiError(401, "Expired"))
    renderPage()
    fireEvent.change(await screen.findByLabelText("Select your resume"), { target: { value: "9" } })
    expect(await screen.findByText("Login destination")).toBeTruthy()
    expect(localStorage.getItem("access_token")).toBeNull()
    expect(api.confirmResumeSkills).not.toHaveBeenCalled()
  })
})
