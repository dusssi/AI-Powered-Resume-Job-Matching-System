import { authFetch } from "./authFetch"
import { notifySessionExpired } from "./authService"
import { apiUrl } from "./apiConfig"

// Learning-progress API client (FR-11).
//
// The backend only accepts resources that exist in the
// project's curated catalogue and only persists the
// explicit lifecycle status, so the client never invents
// a course, price, duration or completion claim.

export class LearningProgressApiError extends Error {
  constructor(status, message) {
    super(message)
    this.name = "LearningProgressApiError"
    this.status = status
  }
}

function responseMessage(status, data) {
  if (status === 401) {
    return "Your session has expired. Please sign in again."
  }

  if (status === 404) {
    return typeof data?.detail === "string" && data.detail
      ? data.detail
      : "The requested resource was not found."
  }

  return typeof data?.detail === "string"
    ? data.detail
    : `The request failed (${status}). Please try again.`
}

export async function request(
  path,
  { method = "GET", body, signal } = {}
) {
  const token = localStorage.getItem("access_token")

  if (!token) {
    throw new LearningProgressApiError(
      401,
      "Please sign in to manage your learning progress.",
    )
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
    throw new LearningProgressApiError(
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
    throw new LearningProgressApiError(
      response.status,
      "The server returned an unreadable response. Please try again.",
    )
  }

  if (!response.ok) {
    if (response.status === 401) {
      notifySessionExpired()
    }

    throw new LearningProgressApiError(
      response.status,
      responseMessage(response.status, data),
    )
  }

  return data
}

// List the signed-in candidate's saved learning items.
export const listLearningItems = ({ signal } = {}) =>
  request("/learning/items", { signal })

// Save a curated resource for a skill gap. ``status`` is
// optional; the backend defaults it to ``saved``.
export const saveLearningItem = (skill, status) =>
  request("/learning/items", {
    method: "POST",
    body:
      status === undefined
        ? { skill }
        : { skill, status },
  })

// Update the honest lifecycle status of a saved item.
export const updateLearningItemStatus = (itemId, status) =>
  request(`/learning/items/${encodeURIComponent(itemId)}`, {
    method: "PATCH",
    body: { status },
  })

// Remove a saved learning item.
export const deleteLearningItem = (itemId) =>
  request(`/learning/items/${encodeURIComponent(itemId)}`, {
    method: "DELETE",
  })
