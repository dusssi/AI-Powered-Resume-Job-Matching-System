import { apiUrl } from "./apiConfig"
import { getAccessToken, notifySessionExpired } from "./authService"

async function greenhouseRequest(path, options = {}) {
  const token = getAccessToken()
  const response = await fetch(apiUrl(path), {
    ...options,
    headers: {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  })
  if (response.status === 401) notifySessionExpired()
  const payload = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(payload.detail || `Greenhouse request failed (${response.status}).`)
  }
  return payload
}

export function getGreenhouseStatus() {
  return greenhouseRequest("/integrations/greenhouse/status")
}

export function syncGreenhouseEntity(entity) {
  if (!["jobs", "candidates", "applications"].includes(entity)) {
    throw new Error("Unsupported Greenhouse sync entity.")
  }
  return greenhouseRequest(`/integrations/greenhouse/sync/${entity}`, { method: "POST" })
}
