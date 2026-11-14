import { notifySessionExpired } from "./authService"
import { apiUrl } from "./apiConfig"

export class SkillGapApiError extends Error {
  constructor(status, message) {
    super(message)
    this.name = "SkillGapApiError"
    this.status = status
  }
}

function responseMessage(status, data) {
  if (status === 401) {
    return "Your session has expired. Please sign in again."
  }

  if (status === 503) {
    return typeof data?.detail === "string" && data.detail
      ? data.detail
      : "The job provider is unavailable right now. Please try again later."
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

    return issues.join(" ") || "Please check your input."
  }

  return typeof data?.detail === "string"
    ? data.detail
    : `The request failed (${status}). Please try again.`
}

async function request(path, { method = "GET", body, signal } = {}) {
  const token = localStorage.getItem("access_token")

  if (!token) {
    throw new SkillGapApiError(401, "Please sign in to continue.")
  }

  const headers = { Authorization: `Bearer ${token}` }
  if (body !== undefined) headers["Content-Type"] = "application/json"

  let response
  try {
    response = await fetch(apiUrl(path), {
      method,
      headers,
      ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
      ...(signal ? { signal } : {}),
    })
  } catch (error) {
    if (error?.name === "AbortError") throw error
    throw new SkillGapApiError(
      0,
      "Unable to reach the server. Check your connection and try again.",
    )
  }

  let data
  try {
    const text = await response.text()
    data = text ? JSON.parse(text) : null
  } catch {
    throw new SkillGapApiError(
      response.status,
      "The server returned an unreadable response. Please try again.",
    )
  }

  if (!response.ok) {
    if (response.status === 401) {
      notifySessionExpired()
    }

    throw new SkillGapApiError(response.status, responseMessage(response.status, data))
  }

  return data
}

// Skill gap for one previously matched job.
// resumeId + jobExternalId come from the job-matching result (external_id).
export const getSkillGap = (resumeId, jobExternalId, { signal } = {}) =>
  request(
    `/jobs/skill-gap/${encodeURIComponent(resumeId)}`,
    { method: "POST", body: { job_external_id: jobExternalId }, signal },
  )

export const getSkillGapHistory = (resumeId, { limit = 20, signal } = {}) =>
  request(`/jobs/skill-gap/${encodeURIComponent(resumeId)}/history?limit=${encodeURIComponent(limit)}`, { signal })

// Learning recommendations for a list of missing skills
// (the skill-gap response's missing_skills).
export const getLearningRecommendations = (skills, { signal } = {}) =>
  request("/learning/recommendations", {
    method: "POST",
    body: { skills },
    signal,
  })
