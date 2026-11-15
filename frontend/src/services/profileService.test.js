import { beforeEach, describe, expect, it, vi } from "vitest"
import {
  PROFILE_NOT_FOUND_DETAIL,
  ProfileApiError,
  confirmResumeSkills,
  createProfileEntry,
  createSkill,
  deleteProfileEntry,
  deleteSkill,
  getProfile,
  getProfileOptions,
  getProfileResumes,
  getSkillSuggestions,
  isMissingProfileError,
  listSkills,
  saveJobPreferences,
  saveProfileBasics,
  updateProfileEntry,
  updateSkill,
} from "./profileService"

function reply(body, status = 200) {
  return {
    status,
    ok: status >= 200 && status < 300,
    text: vi.fn().mockResolvedValue(body === undefined ? "" : JSON.stringify(body)),
  }
}

let fetchMock

beforeEach(() => {
  localStorage.setItem("access_token", "test-jwt")
  fetchMock = vi.fn().mockResolvedValue(reply({ id: 7 }))
  vi.stubGlobal("fetch", fetchMock)
})

describe("profile API client", () => {
  it("uses the same-origin dev proxy by default and authenticates reads", async () => {
    fetchMock.mockResolvedValueOnce(reply({ domains: [], limits: {} }))
    await getProfileOptions()
    await getProfile()

    expect(fetchMock).toHaveBeenNthCalledWith(1, "/api/profile/options", {
      method: "GET",
      headers: { Authorization: "Bearer test-jwt" },
    })
    expect(fetchMock).toHaveBeenNthCalledWith(2, "/api/profile/me", {
      method: "GET",
      headers: { Authorization: "Bearer test-jwt" },
    })
  })

  it("sends complete replacement bodies for both PUT endpoints", async () => {
    const basics = {
      headline: "Engineer", professional_summary: null, current_city: "Pune",
      current_state: null, current_country: "India", phone: null,
      linkedin_url: null, portfolio_url: null, github_url: null,
      experience_level: "mid", total_experience_years: 3.5,
    }
    const preferences = {
      preferred_domains: ["technology"], preferred_roles: ["Developer"],
      preferred_locations: [{ city: "Pune", state: null, country: "India" }],
      preferred_work_modes: ["remote"], open_to_relocation: false,
      career_goals: null,
    }

    await saveProfileBasics(basics)
    await saveJobPreferences(preferences)

    expect(fetchMock).toHaveBeenNthCalledWith(1, "/api/profile/me", {
      method: "PUT",
      headers: { Authorization: "Bearer test-jwt", "Content-Type": "application/json" },
      body: JSON.stringify(basics),
    })
    expect(fetchMock).toHaveBeenNthCalledWith(2, "/api/profile/me/preferences", {
      method: "PUT",
      headers: { Authorization: "Bearer test-jwt", "Content-Type": "application/json" },
      body: JSON.stringify(preferences),
    })
  })

  it.each(["education", "experience", "projects", "certifications", "leadership", "languages"])(
    "uses POST/PATCH/DELETE, not nonexistent collection GET routes, for %s",
    async (collection) => {
      fetchMock.mockResolvedValueOnce(reply({ id: 12 }, 201))
      fetchMock.mockResolvedValueOnce(reply({ id: 12 }))
      fetchMock.mockResolvedValueOnce(reply(undefined, 204))

      expect(await createProfileEntry(collection, { name: "Initial" })).toEqual({ id: 12 })
      await updateProfileEntry(collection, 12, { name: "Revised" })
      expect(await deleteProfileEntry(collection, 12)).toBeNull()

      expect(fetchMock.mock.calls.map(([path, init]) => [path, init.method])).toEqual([
        [`/api/profile/me/${collection}`, "POST"],
        [`/api/profile/me/${collection}/12`, "PATCH"],
        [`/api/profile/me/${collection}/12`, "DELETE"],
      ])
      expect(fetchMock.mock.calls[1][1].body).toBe('{"name":"Revised"}')
      expect(fetchMock.mock.calls[2][1]).not.toHaveProperty("body")
    },
  )

  it("supports skill CRUD and reports the backend duplicate response", async () => {
    fetchMock.mockResolvedValueOnce(reply([{ id: 2, name: "Python" }]))
    fetchMock.mockResolvedValueOnce(reply({ id: 3, name: "SQL" }, 201))
    fetchMock.mockResolvedValueOnce(reply({ detail: "This skill already exists in your profile." }, 409))
    fetchMock.mockResolvedValueOnce(reply({ id: 3, name: "PostgreSQL" }))
    fetchMock.mockResolvedValueOnce(reply(undefined, 204))

    expect(await listSkills()).toHaveLength(1)
    await createSkill({ name: "SQL", category: "technical", proficiency: null })
    await expect(createSkill({ name: " sql " })).rejects.toMatchObject({
      status: 409,
      message: "This skill already exists in your profile.",
    })
    await updateSkill(3, { name: "PostgreSQL" })
    await deleteSkill(3)

    expect(fetchMock.mock.calls.map(([path, init]) => [path, init.method])).toEqual([
      ["/api/profile/me/skills", "GET"], ["/api/profile/me/skills", "POST"],
      ["/api/profile/me/skills", "POST"], ["/api/profile/me/skills/3", "PATCH"],
      ["/api/profile/me/skills/3", "DELETE"],
    ])
  })

  it("reads suggestions without writing and confirms only on an explicit POST", async () => {
    const suggestions = [{ name: "Docker", category: "technical", source: "resume", resume_id: 9 }]
    fetchMock.mockResolvedValueOnce(reply(suggestions))
    expect(await getSkillSuggestions(9)).toEqual(suggestions)
    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(fetchMock.mock.calls[0][0]).toBe("/api/profile/me/skill-suggestions?resume_id=9")
    expect(fetchMock.mock.calls[0][1].method).toBe("GET")

    const body = { resume_id: 9, skills: ["Docker"], category: "technical" }
    fetchMock.mockResolvedValueOnce(reply([{ id: 4, source: "resume_confirmed" }]))
    await confirmResumeSkills(body)
    expect(fetchMock.mock.calls[1]).toEqual([
      "/api/profile/me/skills/from-resume",
      { method: "POST", headers: {
        Authorization: "Bearer test-jwt", "Content-Type": "application/json",
      }, body: JSON.stringify(body) },
    ])
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).not.toHaveProperty("source")
  })

  it("unwraps the actual resume history envelope", async () => {
    const resumes = [{ resume_id: 9, filename: "my-resume.pdf", skills: [] }]
    fetchMock.mockResolvedValueOnce(reply({ user_id: 2, results_count: 1, resumes }))
    expect(await getProfileResumes()).toEqual(resumes)
    expect(fetchMock.mock.calls[0][0]).toBe("/api/resumes/my")
  })

  it("preserves 404, 422 field details, and 401 as typed errors", async () => {
    fetchMock.mockResolvedValueOnce(reply({ detail: "Profile not found." }, 404))
    fetchMock.mockResolvedValueOnce(reply({ detail: [
      { loc: ["body", "preferred_locations", 0, "city"], msg: "Invalid city" },
    ] }, 422))
    fetchMock.mockResolvedValueOnce(reply({ detail: "Invalid credentials" }, 401))

    await expect(getProfile()).rejects.toMatchObject({
      status: 404,
      message: "Profile not found.",
      detail: PROFILE_NOT_FOUND_DETAIL,
    })
    await expect(saveJobPreferences({})).rejects.toMatchObject({
      status: 422, message: "preferred_locations.0.city: Invalid city",
      issues: [{ loc: ["body", "preferred_locations", 0, "city"], msg: "Invalid city" }],
    })
    await expect(getProfileOptions()).rejects.toMatchObject({
      status: 401, message: "Your session has expired. Please sign in again.",
    })
  })

  it("reports missing auth and network failures without fabricating success", async () => {
    localStorage.removeItem("access_token")
    await expect(getProfile()).rejects.toBeInstanceOf(ProfileApiError)
    await expect(getProfile()).rejects.toMatchObject({ status: 401 })
    expect(fetchMock).not.toHaveBeenCalled()

    localStorage.setItem("access_token", "test-jwt")
    fetchMock.mockRejectedValueOnce(new TypeError("fetch failed"))
    await expect(getProfile()).rejects.toMatchObject({
      status: 0, message: "Unable to reach the server. Check your connection and try again.",
    })
  })

  it("classifies only the exact profile-missing 404 as first-time initialization", () => {
    expect(isMissingProfileError(new ProfileApiError(404, PROFILE_NOT_FOUND_DETAIL))).toBe(true)
    // The server detail wins over a localized/rewritten display message.
    expect(isMissingProfileError({
      status: 404,
      detail: "Profile not found.",
      message: "Translation changed",
    })).toBe(true)
    // Punctuation and case are tolerated, but the meaning is not guessed.
    expect(isMissingProfileError({
      status: 404, detail: "  PROFILE NOT FOUND  ", message: "",
    })).toBe(true)

    expect(isMissingProfileError(new ProfileApiError(404, "Not found."))).toBe(false)
    expect(isMissingProfileError(new ProfileApiError(404, "Resume not found."))).toBe(false)
    expect(isMissingProfileError(new ProfileApiError(500, "Profile not found."))).toBe(false)
    expect(isMissingProfileError(new ProfileApiError(0, "Unable to reach the server."))).toBe(false)
    expect(isMissingProfileError(new ProfileApiError(401, "Expired"))).toBe(false)
    expect(isMissingProfileError(null)).toBe(false)
  })

  it("rejects invalid collection names and IDs before any request", async () => {
    expect(() => createProfileEntry("users", {})).toThrow("Unknown profile collection.")
    expect(() => deleteProfileEntry("education", "../1")).toThrow("A valid item ID is required.")
    expect(fetchMock).not.toHaveBeenCalled()
  })
})
