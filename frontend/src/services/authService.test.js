import { beforeEach, describe, expect, it, vi } from "vitest"
import {
  clearSession,
  getAccessToken,
  getStoredUser,
  isAuthenticated,
  notifySessionExpired,
  SESSION_EXPIRED_EVENT,
  storeSession,
} from "./authService"

beforeEach(() => {
  localStorage.clear()
})

describe("auth session storage", () => {
  it("stores and reads back the token and user", () => {
    storeSession({
      user: {
        user_id: 7,
        name: "Candidate",
        email: "candidate@example.test",
        role: "candidate",
      },
      accessToken: "jwt-1",
    })

    expect(getAccessToken()).toBe("jwt-1")
    expect(getStoredUser()).toEqual({
      user_id: 7,
      name: "Candidate",
      email: "candidate@example.test",
      role: "candidate",
    })
    expect(isAuthenticated()).toBe(true)
  })

  it("reports unauthenticated when no token is stored", () => {
    expect(isAuthenticated()).toBe(false)
    expect(getAccessToken()).toBe(null)
    expect(getStoredUser()).toBe(null)
  })

  it("returns null for a malformed stored user", () => {
    localStorage.setItem("user", "{not-json")
    expect(getStoredUser()).toBe(null)
  })

  it("clears both the token and the stored user", () => {
    storeSession({ user: { user_id: 7, role: "candidate" }, accessToken: "jwt-1" })

    clearSession()

    expect(getAccessToken()).toBe(null)
    expect(getStoredUser()).toBe(null)
    expect(isAuthenticated()).toBe(false)
  })

  it("clears the session and emits the expiry event", () => {
    storeSession({ user: { user_id: 7, role: "candidate" }, accessToken: "jwt-1" })
    const onExpired = vi.fn()
    window.addEventListener(SESSION_EXPIRED_EVENT, onExpired)

    notifySessionExpired()

    expect(getAccessToken()).toBe(null)
    expect(getStoredUser()).toBe(null)
    expect(onExpired).toHaveBeenCalledTimes(1)
    window.removeEventListener(SESSION_EXPIRED_EVENT, onExpired)
  })
})
