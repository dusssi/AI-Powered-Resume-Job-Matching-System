import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import CandidateProfile from "./CandidateProfile"
import AppRoutes from "../routes"
import * as api from "../services/profileService"
import { makeProfile, options } from "../test/profileFixtures"

vi.mock("../services/profileService", async (importOriginal) => ({
  ...await importOriginal(),
  getProfileOptions: vi.fn(), getProfile: vi.fn(), getProfileResumes: vi.fn(),
  saveProfileBasics: vi.fn(), saveJobPreferences: vi.fn(),
  createProfileEntry: vi.fn(), updateProfileEntry: vi.fn(), deleteProfileEntry: vi.fn(),
  createSkill: vi.fn(), updateSkill: vi.fn(), deleteSkill: vi.fn(),
  getSkillSuggestions: vi.fn(), confirmResumeSkills: vi.fn(),
}))

function renderProfile() {
  return render(<MemoryRouter initialEntries={["/profile"]}>
    <Routes>
      <Route path="/profile" element={<CandidateProfile />} />
      <Route path="/login" element={<p>Login destination</p>} />
    </Routes>
  </MemoryRouter>)
}

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.setItem("access_token", "test-jwt")
  api.getProfileOptions.mockResolvedValue(options)
  api.getProfile.mockResolvedValue(makeProfile())
  api.getProfileResumes.mockResolvedValue([])
  api.getSkillSuggestions.mockResolvedValue([])
})

describe("Candidate Profile page", () => {
  it("shows loading, empty-profile state and only the backend's completeness", async () => {
    let resolveProfile
    api.getProfile.mockReturnValueOnce(new Promise((resolve) => { resolveProfile = resolve }))
    renderProfile()
    expect(screen.getByText("Loading your profile...")).toBeTruthy()
    resolveProfile(makeProfile({ completeness: { percent: 37, missing_sections: ["skills"] } }))

    expect(await screen.findByText("37%")).toBeTruthy()
    expect(screen.getByText(/Still to add: Skills/)).toBeTruthy()
    expect(screen.getByRole("progressbar", { name: "Profile completeness" }).getAttribute("value")).toBe("37")
    expect(api.getProfile).toHaveBeenCalledTimes(1)
  })

  it("treats only the parent 404 as an empty profile, then saves complete basics", async () => {
    api.getProfile.mockRejectedValueOnce(new api.ProfileApiError(404, "Profile not found."))
      .mockResolvedValueOnce(makeProfile({ headline: "Engineer", completeness: { percent: 18, missing_sections: [] } }))
    api.saveProfileBasics.mockResolvedValue({})
    renderProfile()
    expect(await screen.findByText(/No profile yet/)).toBeTruthy()

    const basics = within(screen.getByRole("region", { name: "The essentials" }))
    fireEvent.change(basics.getByLabelText("Professional headline"), { target: { value: "  Engineer  " } })
    fireEvent.click(basics.getByRole("button", { name: "Save basics" }))

    await waitFor(() => expect(api.saveProfileBasics).toHaveBeenCalledWith(expect.objectContaining({
      headline: "Engineer", professional_summary: null, current_city: null,
      total_experience_years: null,
    })))
    expect(Object.keys(api.saveProfileBasics.mock.calls[0][0])).toHaveLength(11)
    expect(await screen.findByText("18%")).toBeTruthy()
    expect(screen.getByText("Basics saved.")).toBeTruthy()
  })

  it("keeps an unrelated 404 as a retryable error instead of inventing an empty profile", async () => {
    api.getProfile.mockRejectedValueOnce(new api.ProfileApiError(404, "Not found."))
    renderProfile()

    expect(await screen.findByText("We couldn't load your profile")).toBeTruthy()
    expect(screen.getByText("Not found.")).toBeTruthy()
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy()
    expect(screen.queryByText(/No profile yet/)).toBeNull()
    expect(screen.queryByRole("region", { name: "The essentials" })).toBeNull()
  })

  it("keeps a server failure on the first read as an error, not a new profile", async () => {
    api.getProfile.mockRejectedValueOnce(new api.ProfileApiError(500, "Database unavailable."))
    renderProfile()

    expect(await screen.findByText("Database unavailable.")).toBeTruthy()
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy()
    expect(screen.queryByText(/No profile yet/)).toBeNull()
  })

  it("blocks invalid basics locally and shows server 422 fields without clearing the draft", async () => {
    api.saveProfileBasics.mockRejectedValueOnce(new api.ProfileApiError(422, "headline: Too long", [
      { loc: ["body", "headline"], msg: "Too long" },
    ]))
    renderProfile()
    const basics = within(await screen.findByRole("region", { name: "The essentials" }))
    fireEvent.change(basics.getByLabelText("LinkedIn URL"), { target: { value: "javascript:alert(1)" } })
    fireEvent.click(basics.getByRole("button", { name: "Save basics" }))
    expect(await basics.findByText(/complete http/)).toBeTruthy()
    expect(api.saveProfileBasics).not.toHaveBeenCalled()

    fireEvent.change(basics.getByLabelText("LinkedIn URL"), { target: { value: "https://example.test" } })
    fireEvent.change(basics.getByLabelText("Professional headline"), { target: { value: "Engineer" } })
    fireEvent.click(basics.getByRole("button", { name: "Save basics" }))
    expect(await basics.findByText("Too long")).toBeTruthy()
    expect(basics.getByLabelText("Professional headline").value).toBe("Engineer")
  })

  it("replaces preferences with real enum choices and structured locations", async () => {
    api.saveJobPreferences.mockResolvedValue({})
    api.getProfile.mockResolvedValueOnce(makeProfile()).mockResolvedValueOnce(makeProfile({
      preferred_domains: ["technology"], preferred_roles: ["Engineer", "Designer"],
      preferred_locations: [{ city: "Pune", state: null, country: "India" }],
      preferred_work_modes: ["remote"], open_to_relocation: true,
      completeness: { percent: 10, missing_sections: ["basics"] },
    }))
    renderProfile()
    const preferences = within(await screen.findByRole("region", { name: "Job preferences" }))
    fireEvent.click(preferences.getByRole("checkbox", { name: "Technology" }))
    fireEvent.click(preferences.getByRole("checkbox", { name: "Remote" }))
    fireEvent.change(preferences.getByLabelText("Roles you are looking for"), { target: { value: "Engineer\nDesigner" } })
    fireEvent.click(preferences.getByRole("button", { name: /Add location/ }))
    fireEvent.change(preferences.getByLabelText("City"), { target: { value: "Pune" } })
    fireEvent.change(preferences.getByLabelText("Country"), { target: { value: "India" } })
    fireEvent.click(preferences.getByRole("checkbox", { name: "Open to relocation" }))
    fireEvent.click(preferences.getByRole("button", { name: "Save preferences" }))

    await waitFor(() => expect(api.saveJobPreferences).toHaveBeenCalledWith({
      preferred_domains: ["technology"], preferred_roles: ["Engineer", "Designer"],
      preferred_locations: [{ city: "Pune", state: null, country: "India" }],
      preferred_work_modes: ["remote"], open_to_relocation: true, career_goals: null,
    }))
    expect(await screen.findByText("10%")).toBeTruthy()
  })

  it("shows a network failure and a usable retry, without a false success", async () => {
    api.getProfile.mockRejectedValueOnce(new api.ProfileApiError(0, "Unable to reach the server."))
      .mockResolvedValueOnce(makeProfile())
    renderProfile()
    expect(await screen.findByText("Unable to reach the server.")).toBeTruthy()
    expect(screen.queryByRole("region", { name: "The essentials" })).toBeNull()
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))
    expect(await screen.findByRole("region", { name: "The essentials" })).toBeTruthy()
  })

  it("clears stored credentials and navigates on an expired initial session", async () => {
    localStorage.setItem("user", '{"name":"Candidate"}')
    api.getProfileOptions.mockRejectedValueOnce(new api.ProfileApiError(401, "Expired"))
    renderProfile()
    expect(await screen.findByText("Login destination")).toBeTruthy()
    expect(localStorage.getItem("access_token")).toBeNull()
    expect(localStorage.getItem("user")).toBeNull()
  })

  it("clears credentials on a 401 during a save, without reporting success", async () => {
    api.saveProfileBasics.mockRejectedValueOnce(new api.ProfileApiError(401, "Expired"))
    renderProfile()
    const basics = within(await screen.findByRole("region", { name: "The essentials" }))
    fireEvent.click(basics.getByRole("button", { name: "Save basics" }))
    expect(await screen.findByText("Login destination")).toBeTruthy()
    expect(localStorage.getItem("access_token")).toBeNull()
  })

  it("treats a lost save response as uncertain and offers a guarded reload", async () => {
    api.saveProfileBasics.mockRejectedValueOnce(new api.ProfileApiError(0, "Offline"))
    api.getProfile.mockResolvedValue(makeProfile())
    vi.spyOn(window, "confirm").mockReturnValue(false)
    renderProfile()
    const basics = within(await screen.findByRole("region", { name: "The essentials" }))
    fireEvent.change(basics.getByLabelText("Professional headline"), { target: { value: "Draft headline" } })
    fireEvent.click(basics.getByRole("button", { name: "Save basics" }))
    expect(await screen.findByText(/change may have succeeded/)).toBeTruthy()
    expect(screen.queryByText("Basics saved.")).toBeNull()
    fireEvent.click(screen.getByRole("button", { name: "Reload profile" }))
    expect(window.confirm).toHaveBeenCalled()
    expect(basics.getByLabelText("Professional headline").value).toBe("Draft headline")
  })

  it("protects /profile while retaining existing login and MVP routes", async () => {
    localStorage.clear()
    window.history.replaceState({}, "", "/profile")
    render(<AppRoutes />)
    expect(await screen.findByRole("heading", { name: "Welcome back" })).toBeTruthy()
    expect(screen.getByText("Sign in to continue to your AI-powered job matching.")).toBeTruthy()
    expect(api.getProfile).not.toHaveBeenCalled()
    window.history.replaceState({}, "", "/")
  })
})
