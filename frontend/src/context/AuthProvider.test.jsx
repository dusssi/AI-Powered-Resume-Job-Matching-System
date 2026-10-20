import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"
import { AuthProvider } from "./AuthProvider"
import { useAuth } from "./authContext"
import { getCurrentUser } from "../services/api"
import { getAccessToken, getStoredUser } from "../services/authService"

vi.mock("../services/api", () => ({
  getCurrentUser: vi.fn(),
}))

function Probe() {
  const { user, isAuthenticated, isReady, login, logout } = useAuth()

  return (
    <div>
      <span data-testid="ready">{String(isReady)}</span>
      <span data-testid="authenticated">{String(isAuthenticated)}</span>
      <span data-testid="role">{user?.role ?? "none"}</span>
      <button
        type="button"
        onClick={() =>
          login(
            { user_id: 9, name: "Recruiter", email: "r@example.com", role: "recruiter" },
            "token-9"
          )
        }
      >
        login
      </button>
      <button type="button" onClick={logout}>logout</button>
    </div>
  )
}

function renderAuth() {
  return render(
    <MemoryRouter>
      <AuthProvider>
        <Probe />
      </AuthProvider>
    </MemoryRouter>
  )
}

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
})

describe("AuthProvider", () => {
  it("starts unauthenticated and ready when no token is stored", async () => {
    renderAuth()

    expect((await screen.findByTestId("ready")).textContent).toBe("true")
    expect(screen.getByTestId("authenticated").textContent).toBe("false")
    expect(screen.getByTestId("role").textContent).toBe("none")
  })

  it("restores a valid stored session from /auth/me", async () => {
    localStorage.setItem("access_token", "valid-jwt")
    getCurrentUser.mockResolvedValueOnce({
      user_id: 7,
      name: "Candidate",
      email: "candidate@example.test",
      role: "candidate",
    })

    renderAuth()

    await waitFor(() =>
      expect(screen.getByTestId("ready").textContent).toBe("true")
    )
    expect(screen.getByTestId("authenticated").textContent).toBe("true")
    expect(screen.getByTestId("role").textContent).toBe("candidate")
    expect(getStoredUser()).toMatchObject({ user_id: 7, role: "candidate" })
  })

  it("treats the user as signed out when session validation fails", async () => {
    localStorage.setItem("access_token", "stale-jwt")
    getCurrentUser.mockRejectedValueOnce(new Error("Invalid or expired authentication token."))

    renderAuth()

    await waitFor(() =>
      expect(screen.getByTestId("ready").textContent).toBe("true")
    )
    expect(screen.getByTestId("authenticated").textContent).toBe("false")
    expect(screen.getByTestId("role").textContent).toBe("none")
  })

  it("login stores the session and marks the user authenticated", () => {
    renderAuth()

    fireEvent.click(screen.getByRole("button", { name: "login" }))

    expect(screen.getByTestId("authenticated").textContent).toBe("true")
    expect(screen.getByTestId("role").textContent).toBe("recruiter")
    expect(getAccessToken()).toBe("token-9")
  })

  it("logout clears the session and marks the user unauthenticated", async () => {
    localStorage.setItem("access_token", "valid-jwt")
    getCurrentUser.mockResolvedValueOnce({ user_id: 7, role: "candidate" })

    renderAuth()

    await waitFor(() =>
      expect(screen.getByTestId("authenticated").textContent).toBe("true")
    )

    fireEvent.click(screen.getByRole("button", { name: "logout" }))

    expect(screen.getByTestId("authenticated").textContent).toBe("false")
    expect(getAccessToken()).toBe(null)
  })
})
