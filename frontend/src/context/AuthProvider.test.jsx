import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"
import { AuthProvider } from "./AuthProvider"
import { useAuth } from "./authContext"
import { bootstrapSupabaseUser } from "../services/api"
import { getAccessToken, getStoredUser } from "../services/authService"

vi.mock("../services/supabase", () => ({ supabase: null }))
vi.mock("../services/api", () => ({ bootstrapSupabaseUser: vi.fn() }))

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
beforeEach(() => { vi.clearAllMocks(); localStorage.clear() })

describe("AuthProvider", () => {
  it("starts ready and unauthenticated when Supabase is not configured", () => {
    renderAuth()
    expect(screen.getByTestId("ready")).toHaveTextContent("true")
    expect(screen.getByTestId("authenticated")).toHaveTextContent("false")
    expect(screen.getByTestId("role")).toHaveTextContent("none")
  })
  it("login stores the session and authoritative application role", () => {
    renderAuth()
    fireEvent.click(screen.getByRole("button", { name: "login" }))
    expect(screen.getByTestId("authenticated")).toHaveTextContent("true")
    expect(screen.getByTestId("role")).toHaveTextContent("recruiter")
    expect(getAccessToken()).toBe("token-9")
    expect(getStoredUser()).toMatchObject({ user_id: 9, role: "recruiter" })
  })
  it("logout clears the stored session", async () => {
    renderAuth()
    fireEvent.click(screen.getByRole("button", { name: "login" }))
    fireEvent.click(screen.getByRole("button", { name: "logout" }))
    await waitFor(() => expect(screen.getByTestId("authenticated")).toHaveTextContent("false"))
    expect(getAccessToken()).toBeNull()
  })
})
