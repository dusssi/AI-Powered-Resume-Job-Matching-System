// The browser uses a same-origin API path by default. Vite proxies it in
// development; production deployments should proxy /api to FastAPI or set
// VITE_API_BASE_URL to the deployed API origin (with matching backend CORS).
const configuredBase = import.meta.env.VITE_API_BASE_URL?.trim() || "/api"
const apiBase = configuredBase.replace(/\/+$/, "")

export function apiUrl(path) {
  if (!path.startsWith("/")) {
    throw new Error("API paths must start with /.")
  }

  return `${apiBase}${path}`
}
