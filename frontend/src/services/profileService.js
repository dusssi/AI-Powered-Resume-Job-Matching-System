import { authFetch } from "./authFetch"
import { notifySessionExpired } from "./authService"
import { apiUrl } from "./apiConfig"

// The backend's GET /profile/me returns 404 with this exact detail
// when the signed-in candidate has not created a profile yet. It is
// an initialization state, not a failed read. Keep the marker in one
// place so the page does not depend on a presentation string check.
export const PROFILE_NOT_FOUND_DETAIL = "Profile not found."

export class ProfileApiError extends Error {
  constructor(status, message, issues = [], detail = null) {
    super(message)
    this.name = "ProfileApiError"
    this.status = status
    this.issues = issues
    // Raw server `detail` (when it is a string), kept separately from
    // the user-facing message so callers can classify responses
    // without parsing display text.
    this.detail = typeof detail === "string" ? detail : null
  }
}

/**
 * True only for the first-time-profile response from GET /profile/me.
 *
 * A 404 is not enough on its own: an unrelated missing route, a proxy
 * 404, or any other API failure must still surface as an error. The
 * server detail (or the already-normalized message for callers that
 * construct the error directly) must identify the missing profile.
 */
export function isMissingProfileError(error) {
  if (!error || error.status !== 404) return false

  const detail =
    typeof error.detail === "string" && error.detail.trim()
      ? error.detail
      : typeof error.message === "string"
        ? error.message
        : ""

  return detail
    .trim()
    .replace(/[.!?]+$/, "")
    .toLowerCase() === "profile not found"
}

function responseMessage(status, data) {
  if (status === 401) {
    return "Your session has expired. Please sign in again."
  }

  if (Array.isArray(data?.detail)) {
    const issues = data.detail
      .slice(0, 3)
      .map(({ loc, msg }) => {
        const field = Array.isArray(loc)
          ? loc.filter((part) => part !== "body").join(".")
          : ""
        return field ? `${field}: ${msg}` : msg
      })
      .filter(Boolean)

    return issues.join(" ") || "Please check the highlighted fields."
  }

  return typeof data?.detail === "string"
    ? data.detail
    : `The request failed (${status}). Please try again.`
}

async function request(path, { method = "GET", body, signal } = {}) {
  const token = localStorage.getItem("access_token")

  if (!token) {
    throw new ProfileApiError(401, "Please sign in to manage your profile.")
  }

  const headers = { Authorization: `Bearer ${token}` }
  if (body !== undefined) headers["Content-Type"] = "application/json"

  let response
  try {
    response = await authFetch(apiUrl(path), {
      method,
      headers,
      ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
      ...(signal ? { signal } : {}),
    })
  } catch (error) {
    if (error?.name === "AbortError") throw error
    throw new ProfileApiError(
      0,
      "Unable to reach the server. Check your connection and try again.",
    )
  }

  if (response.status === 204) return null

  let data
  try {
    const text = await response.text()
    data = text ? JSON.parse(text) : null
  } catch {
    throw new ProfileApiError(
      response.status,
      "The server returned an unreadable response. Please try again.",
    )
  }

  if (!response.ok) {
    if (response.status === 401) {
      notifySessionExpired()
    }

    throw new ProfileApiError(
      response.status,
      responseMessage(response.status, data),
      Array.isArray(data?.detail) ? data.detail : [],
      typeof data?.detail === "string" ? data.detail : null,
    )
  }

  return data
}

const COLLECTIONS = new Set([
  "education",
  "experience",
  "projects",
  "certifications",
])

function collectionPath(collection) {
  if (!COLLECTIONS.has(collection)) {
    throw new Error("Unknown profile collection.")
  }
  return `/profile/me/${collection}`
}

function itemPath(path, id) {
  if (!Number.isSafeInteger(Number(id)) || Number(id) < 1) {
    throw new Error("A valid item ID is required.")
  }
  return `${path}/${Number(id)}`
}

export const getProfileOptions = ({ signal } = {}) =>
  request("/profile/options", { signal })

export const getProfile = ({ signal } = {}) =>
  request("/profile/me", { signal })

export const saveProfileBasics = (body) =>
  request("/profile/me", { method: "PUT", body })

export const saveJobPreferences = (body) =>
  request("/profile/me/preferences", { method: "PUT", body })

export const createProfileEntry = (collection, body) =>
  request(collectionPath(collection), { method: "POST", body })

export const updateProfileEntry = (collection, id, body) =>
  request(itemPath(collectionPath(collection), id), { method: "PATCH", body })

export const deleteProfileEntry = (collection, id) =>
  request(itemPath(collectionPath(collection), id), { method: "DELETE" })

export const listSkills = () => request("/profile/me/skills")

export const createSkill = (body) =>
  request("/profile/me/skills", { method: "POST", body })

export const updateSkill = (id, body) =>
  request(itemPath("/profile/me/skills", id), { method: "PATCH", body })

export const deleteSkill = (id) =>
  request(itemPath("/profile/me/skills", id), { method: "DELETE" })

export const getSkillSuggestions = (resumeId, { signal } = {}) =>
  request(`/profile/me/skill-suggestions?resume_id=${encodeURIComponent(resumeId)}`, { signal })

export const confirmResumeSkills = (body) =>
  request("/profile/me/skills/from-resume", { method: "POST", body })

export async function getProfileResumes({ signal } = {}) {
  // /resumes/my returns an envelope, unlike the profile collection reads.
  const data = await request("/resumes/my", { signal })
  if (!Array.isArray(data?.resumes)) {
    throw new ProfileApiError(502, "The server returned an unexpected resume list.")
  }
  return data.resumes
}
