import { useCallback, useEffect, useMemo, useState } from "react"
import { useNavigate } from "react-router-dom"
import { getCurrentUser, logoutUser } from "../services/api"
import { clearSession, getAccessToken, SESSION_EXPIRED_EVENT, storeSession } from "../services/authService"
import { AuthContext } from "./authContext"

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [isReady, setIsReady] = useState(() => !getAccessToken())
  const navigate = useNavigate()

  useEffect(() => {
    let active = true
    const token = getAccessToken()
    if (!token) {
      clearSession()
      return () => { active = false }
    }

    getCurrentUser()
      .then((current) => {
        if (active) {
          storeSession({ user: current, accessToken: token })
          setUser(current)
        }
      })
      .catch(() => {
        if (active) {
          clearSession()
          setUser(null)
        }
      })
      .finally(() => {
        if (active) setIsReady(true)
      })

    return () => { active = false }
  }, [])

  useEffect(() => {
    function handleExpired() { setUser(null); navigate("/login", { replace:true, state:{sessionExpired:true} }) }
    window.addEventListener(SESSION_EXPIRED_EVENT, handleExpired)
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, handleExpired)
  }, [navigate])

  const login = useCallback((sessionUser, accessToken) => { storeSession({user:sessionUser,accessToken}); setUser(sessionUser) }, [])
  const logout = useCallback(async () => {
    try { await logoutUser() } catch { /* Local sign-out must still complete when the API is unreachable. */ }
    finally { clearSession(); setUser(null) }
  }, [])
  const value = useMemo(() => ({user,isReady,isAuthenticated:Boolean(user),login,logout}), [user,isReady,login,logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
