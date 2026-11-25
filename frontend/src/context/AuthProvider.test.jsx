import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"
import { AuthProvider } from "./AuthProvider"
import { useAuth } from "./authContext"
import { getAccessToken, getStoredUser } from "../services/authService"
import { getCurrentUser } from "../services/api"

vi.mock("../services/api", () => ({ getCurrentUser: vi.fn(), logoutUser: vi.fn().mockResolvedValue(undefined) }))

function Probe() {
  const { user, isAuthenticated, isReady, login, logout } = useAuth()
  return <div>
    <span data-testid="ready">{String(isReady)}</span>
    <span data-testid="authenticated">{String(isAuthenticated)}</span>
    <span data-testid="role">{user?.role ?? "none"}</span>
    <button type="button" onClick={() => login({ user_id: 9, name: "Recruiter", email: "r@example.com", role: "recruiter" }, "token-9")}>login</button>
    <button type="button" onClick={logout}>logout</button>
  </div>
}
function renderAuth() {
  return render(<MemoryRouter><AuthProvider><Probe /></AuthProvider></MemoryRouter>)
}
beforeEach(() => { vi.clearAllMocks(); localStorage.clear(); getCurrentUser.mockResolvedValue(null) })

describe("AuthProvider", () => {
  it("starts ready and unauthenticated when no local token is stored", () => {
    renderAuth()
    expect(screen.getByTestId("ready").textContent).toBe("true")
    expect(screen.getByTestId("authenticated").textContent).toBe("false")
    expect(screen.getByTestId("role").textContent).toBe("none")
  })
  it("login stores the session and authoritative application role", () => {
    renderAuth()
    fireEvent.click(screen.getByRole("button", { name: "login" }))
    expect(screen.getByTestId("authenticated").textContent).toBe("true")
    expect(screen.getByTestId("role").textContent).toBe("recruiter")
    expect(getAccessToken()).toBe("token-9")
    expect(getStoredUser()).toMatchObject({ user_id: 9, role: "recruiter" })
  })
  it("logout clears the stored session", async () => {
    renderAuth()
    fireEvent.click(screen.getByRole("button", { name: "login" }))
    fireEvent.click(screen.getByRole("button", { name: "logout" }))
    await waitFor(() => expect(screen.getByTestId("authenticated").textContent).toBe("false"))
    expect(getAccessToken()).toBeNull()
  })
  it("restores a locally stored token by validating it with the backend", async () => {
    localStorage.setItem("access_token", "stored-token")
    getCurrentUser.mockResolvedValue({
      user_id: 12, name: "Candidate", email: "candidate@example.test", role: "candidate",
    })

    renderAuth()

    await waitFor(() => expect(screen.getByTestId("authenticated").textContent).toBe("true"))
    expect(getCurrentUser).toHaveBeenCalledOnce()
    expect(getStoredUser()).toMatchObject({ user_id: 12, role: "candidate" })
  })
})
