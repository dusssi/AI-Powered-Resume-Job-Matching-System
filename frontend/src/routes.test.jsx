import { beforeEach, describe, expect, it, vi } from "vitest"
import { render, screen } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { ProtectedRoute } from "./routes"
import { useAuth } from "./context/authContext"

vi.mock("./context/authContext", () => ({ useAuth: vi.fn() }))

function renderProtected() {
  return render(
    <MemoryRouter initialEntries={["/dashboard"]}>
      <Routes>
        <Route path="/login" element={<p>Login page</p>} />
        <Route path="/" element={<p>Home page</p>} />
        <Route path="/dashboard" element={<ProtectedRoute roles={["candidate"]}><p>Dashboard content</p></ProtectedRoute>} />
      </Routes>
    </MemoryRouter>
  )
}

beforeEach(() => { vi.clearAllMocks(); localStorage.clear() })

describe("ProtectedRoute", () => {
  it("shows a loading state while the session is being restored", () => {
    useAuth.mockReturnValue({ isReady: false, isAuthenticated: false, user: null })
    renderProtected()
    expect(screen.getByText("Loading session…")).toBeTruthy()
  })

  it("redirects unauthenticated users to the login page", async () => {
    useAuth.mockReturnValue({ isReady: true, isAuthenticated: false, user: null })
    renderProtected()
    expect(await screen.findByText("Login page")).toBeTruthy()
  })

  it("renders children for an authenticated user with an allowed role", async () => {
    useAuth.mockReturnValue({ isReady: true, isAuthenticated: true, user: { role: "candidate" } })
    renderProtected()
    expect(await screen.findByText("Dashboard content")).toBeTruthy()
  })

  it("redirects a user whose role is not allowed for the route", async () => {
    useAuth.mockReturnValue({ isReady: true, isAuthenticated: true, user: { role: "recruiter" } })
    renderProtected()
    expect(await screen.findByText("Home page")).toBeTruthy()
  })
})
