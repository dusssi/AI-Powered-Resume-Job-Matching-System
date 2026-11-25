/** Cookie sessions use a non-secret UI marker; bearer clients remain compatible. */
export function authFetch(url, options = {}) {
  const headers = { ...(options.headers || {}) }
  if (headers.Authorization === "Bearer cookie-session") {
    delete headers.Authorization
    const csrf = document.cookie.split("; ").find(value => value.startsWith("careermatch_csrf="))
    if (csrf) headers["X-CSRF-Token"] = decodeURIComponent(csrf.slice("careermatch_csrf=".length))
    return fetch(url, { ...options, headers, credentials: "same-origin" })
  }
  return fetch(url, options)
}
