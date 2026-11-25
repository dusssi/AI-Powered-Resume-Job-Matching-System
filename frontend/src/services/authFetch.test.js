import { afterEach, expect, it, vi } from "vitest"
import { authFetch } from "./authFetch"

afterEach(() => { vi.unstubAllGlobals(); document.cookie = "careermatch_csrf=; Max-Age=0; path=/" })

it("sends cookie credentials and CSRF without a bearer marker", async () => {
  document.cookie = "careermatch_csrf=bound-token; path=/"
  const fetchMock = vi.fn().mockResolvedValue({ ok: true })
  vi.stubGlobal("fetch", fetchMock)
  await authFetch("/api/auth/logout", { method: "POST", headers: { Authorization: "Bearer cookie-session" } })
  expect(fetchMock).toHaveBeenCalledWith("/api/auth/logout", {
    method: "POST", headers: { "X-CSRF-Token": "bound-token" }, credentials: "same-origin",
  })
})
