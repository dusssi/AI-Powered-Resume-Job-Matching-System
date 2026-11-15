import { beforeEach, describe, expect, it, vi } from "vitest"
import { render, screen } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { GuestRoute, ProtectedRoute } from "./routes"
import { useAuth } from "./context/authContext"

vi.mock("./context/authContext", () => ({ useAuth: vi.fn() }))

function renderAt(path) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/login" element={<GuestRoute><p>Login form</p></GuestRoute>} />
        <Route path="/register" element={<GuestRoute><p>Register form</p></GuestRoute>} />
        <Route path="/dashboard" element={<p>Candidate dashboard</p>} />
        <Route path="/recruiter" element={<p>Recruiter workspace</p>} />
        <Route path="/" element={<p>Home page</p>} />
        <Route
          path="/profile"
          element={<ProtectedRoute roles={["candidate"]}><p>Profile page</p></ProtectedRoute>}
        />
      </Routes>
    </MemoryRouter>
  )
}

function session({ isAuthenticated, isReady = true, role = "candidate" }) {
  useAuth.mockReturnValue({
    isAuthenticated,
    isReady,
    user: isAuthenticated ? { user_id: 1, name: "Ada", email: "ada@example.test", role } : null,
    login: vi.fn(),
    logout: vi.fn(),
  })
}

beforeEach(() => {
  vi.resetAllMocks()
})

describe("guest-only routes", () => {
  it("sends an authenticated candidate from /login to the candidate home", () => {
    session({ isAuthenticated: true, role: "candidate" })
    renderAt("/login")
    expect(screen.getByText("Candidate dashboard")).toBeTruthy()
    expect(screen.queryByText("Login form")).toBeNull()
  })

  it("sends an authenticated recruiter from /register to the recruiter home", () => {
    session({ isAuthenticated: true, role: "recruiter" })
    renderAt("/register")
    expect(screen.getByText("Recruiter workspace")).toBeTruthy()
    expect(screen.queryByText("Register form")).toBeNull()
  })

  it("shows the auth form to an unauthenticated visitor", () => {
    session({ isAuthenticated: false })
    renderAt("/login")
    expect(screen.getByText("Login form")).toBeTruthy()
  })

  it("waits for session resolution before redirecting", () => {
    session({ isAuthenticated: true, isReady: false })
    renderAt("/login")
    expect(screen.getByRole("status").textContent).toMatch(/loading session/i)
  })
})

describe("protected routes", () => {
  it("redirects an unauthenticated visitor to login", () => {
    session({ isAuthenticated: false })
    renderAt("/profile")
    expect(screen.getByText("Login form")).toBeTruthy()
  })

  it("keeps a recruiter out of candidate-only pages with a safe redirect", () => {
    session({ isAuthenticated: true, role: "recruiter" })
    renderAt("/profile")
    expect(screen.getByText("Home page")).toBeTruthy()
    expect(screen.queryByText("Profile page")).toBeNull()
  })

  it("renders the page for an allowed role", () => {
    session({ isAuthenticated: true, role: "candidate" })
    renderAt("/profile")
    expect(screen.getByText("Profile page")).toBeTruthy()
  })
})
