import { supabase } from "./supabase"

const TOKEN_KEY = "access_token"
const USER_KEY = "user"
export const SESSION_EXPIRED_EVENT = "auth:session-expired"

export function getAccessToken() { return localStorage.getItem(TOKEN_KEY) }
export function getStoredUser() {
  try { const raw = localStorage.getItem(USER_KEY); return raw ? JSON.parse(raw) : null } catch { return null }
}
export function storeSession({ user, accessToken }) {
  if (accessToken) localStorage.setItem(TOKEN_KEY, accessToken)
  localStorage.setItem(USER_KEY, JSON.stringify(user))
}
export function updateAccessToken(accessToken) {
  if (accessToken) localStorage.setItem(TOKEN_KEY, accessToken)
}
export function clearSession() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
}
export function isAuthenticated() { return Boolean(getAccessToken()) }
export function notifySessionExpired() {
  clearSession()
  window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))
}
export async function signOutSupabase() {
  try { if (supabase) await supabase.auth.signOut() } finally { clearSession() }
}
