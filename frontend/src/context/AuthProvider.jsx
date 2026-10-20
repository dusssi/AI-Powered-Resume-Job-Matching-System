import { useCallback, useEffect, useMemo, useState } from "react"
import { useNavigate } from "react-router-dom"

import { getCurrentUser } from "../services/api"
import {
  clearSession,
  getAccessToken,
  getStoredUser,
  SESSION_EXPIRED_EVENT,
  storeSession,
} from "../services/authService"
import { AuthContext } from "./authContext"

// Restores and validates the stored session on mount by
// calling /auth/me, which returns the authoritative identity
// and role from the backend. A missing, invalid, or expired
// token resolves to no signed-in user rather than trusting
// stale localStorage state.
export function AuthProvider({ children }) {
  const [user, setUser] = useState(getStoredUser())
  const [isReady, setIsReady] = useState(false)
  const navigate = useNavigate()

  useEffect(() => {
    let active = true

    async function restore() {
      if (!getAccessToken()) {
        if (active) setIsReady(true)
        return
      }

      try {
        const current = await getCurrentUser()
        if (active) {
          storeSession({
            user: current,
            accessToken: getAccessToken(),
          })
          setUser(current)
        }
      } catch {
        // A 401 has already cleared the stored session through
        // the API client's session-expired handler. For other
        // failures (for example a transient network error) the
        // stored token is left in place so a retry can succeed,
        // but the user is not treated as signed in until the
        // identity has been confirmed.
        if (active) setUser(null)
      } finally {
        if (active) setIsReady(true)
      }
    }

    restore()

    return () => {
      active = false
    }
  }, [])

  // React to a 401 from any API client: sign out and return
  // the user to the login page with a "session expired" notice.
  useEffect(() => {
    function handleSessionExpired() {
      setUser(null)
      navigate("/login", {
        replace: true,
        state: { sessionExpired: true },
      })
    }

    window.addEventListener(SESSION_EXPIRED_EVENT, handleSessionExpired)

    return () => {
      window.removeEventListener(SESSION_EXPIRED_EVENT, handleSessionExpired)
    }
  }, [navigate])

  const login = useCallback((sessionUser, accessToken) => {
    storeSession({ user: sessionUser, accessToken })
    setUser(sessionUser)
  }, [])

  const logout = useCallback(() => {
    clearSession()
    setUser(null)
  }, [])

  const value = useMemo(
    () => ({
      user,
      isReady,
      isAuthenticated: Boolean(user),
      login,
      logout,
    }),
    [user, isReady, login, logout],
  )

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  )
}
