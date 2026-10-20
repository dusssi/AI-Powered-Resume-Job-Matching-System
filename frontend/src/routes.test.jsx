import { beforeEach, describe, expect, it, vi } from "vitest"
import { render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { AuthProvider } from "./context/AuthProvider"
import { ProtectedRoute } from "./routes"
import { getCurrentUser } from "./services/api"

vi.mock("./services/api", () => ({
  getCurrentUser: vi.fn(),
  registerUser: vi.fn(),
  loginUser: vi.fn(),
  uploadResume: vi.fn(),
  getMatchedJobs: vi.fn(),
  getResume: vi.fn(),
  getMyResumes: vi.fn(),
}))

function renderProtected({ roles } = {}) {
  return render(
    <MemoryRouter initialEntries={["/dashboard"]}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<p>Login page</p>} />
          <Route path="/" element={<p>Home page</p>} />
          <Route
            path="/dashboard"
            element={
              <ProtectedRoute roles={roles}>
                <p>Dashboard content</p>
              </ProtectedRoute>
            }
          />
        </Routes>
      </AuthProvider>
    </MemoryRouter>
  )
}

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
})

describe("ProtectedRoute", () => {
  it("shows a loading state while the session is being restored", () => {
    localStorage.setItem("access_token", "valid-jwt")
    getCurrentUser.mockReturnValueOnce(new Promise(() => {}))

    renderProtected({ roles: ["candidate"] })

    expect(screen.getByText("Loading session…")).toBeTruthy()
  })

  it("redirects unauthenticated users to the login page", async () => {
    renderProtected({ roles: ["candidate"] })

    await waitFor(() => expect(screen.getByText("Login page")).toBeTruthy())
  })

  it("renders children for an authenticated user with an allowed role", async () => {
    localStorage.setItem("access_token", "valid-jwt")
    getCurrentUser.mockResolvedValueOnce({
      user_id: 7,
      name: "Candidate",
      email: "candidate@example.test",
      role: "candidate",
    })

    renderProtected({ roles: ["candidate"] })

    await waitFor(() => expect(screen.getByText("Dashboard content")).toBeTruthy())
  })

  it("redirects a user whose role is not allowed for the route", async () => {
    localStorage.setItem("access_token", "valid-jwt")
    getCurrentUser.mockResolvedValueOnce({
      user_id: 7,
      name: "Recruiter",
      email: "recruiter@example.test",
      role: "recruiter",
    })

    renderProtected({ roles: ["candidate"] })

    await waitFor(() => expect(screen.getByText("Home page")).toBeTruthy())
  })
})
