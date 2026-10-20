// Central authentication session helpers.
//
// The access token and the signed-in user's identity
// (including their authoritative role) are kept in
// localStorage so a page reload can restore the session.
// This module only manages that stored state. Validating
// the token against the backend happens in the auth
// context through the /auth/me endpoint, because the
// backend re-reads the authoritative role from the
// database on every guarded request.

const TOKEN_KEY = "access_token"
const USER_KEY = "user"

// Emitted when the backend rejects a request with 401 so
// the React tree can route back to the login page with a
// "session expired" notice.
export const SESSION_EXPIRED_EVENT = "auth:session-expired"

export function getAccessToken() {
  return localStorage.getItem(TOKEN_KEY)
}

export function getStoredUser() {
  try {
    const raw = localStorage.getItem(USER_KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

export function storeSession({ user, accessToken }) {
  localStorage.setItem(TOKEN_KEY, accessToken)
  localStorage.setItem(USER_KEY, JSON.stringify(user))
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
}

export function isAuthenticated() {
  return Boolean(getAccessToken())
}

// Called by the API clients when the backend rejects a
// request with 401. Clears the stored session and emits an
// event so the app can sign the user out and return them
// to the login page predictably.
export function notifySessionExpired() {
  clearSession()
  window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))
}
