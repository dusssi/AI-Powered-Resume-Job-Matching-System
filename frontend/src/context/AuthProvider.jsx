import { useCallback, useEffect, useMemo, useState } from "react"
import { useNavigate } from "react-router-dom"
import { bootstrapSupabaseUser, getCurrentUser } from "../services/api"
import { clearSession, getAccessToken, getStoredUser, SESSION_EXPIRED_EVENT, storeSession, updateAccessToken, signOutSupabase } from "../services/authService"
import { supabase } from "../services/supabase"
import { AuthContext } from "./authContext"

export function AuthProvider({ children }) {
  const [user, setUser] = useState(getStoredUser())
  const [isReady, setIsReady] = useState(false)
  const navigate = useNavigate()

  const restoreSession = useCallback(async (session) => {
    if (!session?.access_token) { clearSession(); setUser(null); return }
    updateAccessToken(session.access_token)
    try {
      // Bootstrap lazily maps confirmed Supabase UUID to the pre-existing
      // integer user ID, preserving ownership and role data.
      const current = await bootstrapSupabaseUser(session.access_token, session.user?.user_metadata?.name || "")
      storeSession({ user: current, accessToken: session.access_token })
      setUser(current)
    } catch (error) {
      clearSession(); setUser(null)
      throw error
    }
  }, [])

  useEffect(() => {
    let active = true
    if (!supabase) { setIsReady(true); return () => { active = false } }
    supabase.auth.getSession().then(async ({ data, error }) => {
      if (!active) return
      if (error) { clearSession(); setUser(null); setIsReady(true); return }
      try { if (data.session) await restoreSession(data.session); else { clearSession(); setUser(null) } }
      catch { /* no stale identity is treated as authenticated */ }
      finally { if (active) setIsReady(true) }
    })
    const { data: { subscription } } = supabase.auth.onAuthStateChange((event, session) => {
      if (!active) return
      if (event === "SIGNED_OUT" || !session) { clearSession(); setUser(null); return }
      // Supabase owns refresh/rotation; update the API bearer token on refresh.
      updateAccessToken(session.access_token)
      if (event === "TOKEN_REFRESHED") {
        bootstrapSupabaseUser(session.access_token, session.user?.user_metadata?.name || "")
          .then(current => { if (active) { storeSession({ user: current, accessToken: session.access_token }); setUser(current) } })
          .catch(() => { if (active) { clearSession(); setUser(null) } })
      }
    })
    return () => { active = false; subscription.unsubscribe() }
  }, [restoreSession])

  useEffect(() => {
    function handleExpired() { setUser(null); navigate("/login", { replace:true, state:{sessionExpired:true} }) }
    window.addEventListener(SESSION_EXPIRED_EVENT, handleExpired)
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, handleExpired)
  }, [navigate])

  const login = useCallback((sessionUser, accessToken) => { storeSession({user:sessionUser,accessToken}); setUser(sessionUser) }, [])
  const logout = useCallback(async () => { await signOutSupabase(); setUser(null) }, [])
  const value = useMemo(() => ({user,isReady,isAuthenticated:Boolean(user),login,logout}), [user,isReady,login,logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
