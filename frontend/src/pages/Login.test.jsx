import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { AuthProvider } from "../context/AuthProvider"
import Login from "./Login"
import { loginUser } from "../services/api"
import { getStoredUser } from "../services/authService"

vi.mock("../services/api", () => ({
  loginUser: vi.fn(),
  getCurrentUser: vi.fn(),
}))

function renderLogin(state) {
  return render(
    <MemoryRouter initialEntries={[{ pathname: "/login", state }]}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/profile" element={<p>Profile destination</p>} />
          <Route path="/upload-resume" element={<p>Upload destination</p>} />
          <Route path="/recruiter" element={<p>Recruiter destination</p>} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>
  )
}

beforeEach(() => {
  vi.resetAllMocks()
  // Match the real backend contract: the identity, including
  // the authoritative role, is nested under `user`.
  loginUser.mockResolvedValue({
    message: "Login successful.",
    user: {
      user_id: 7,
      name: "Candidate",
      email: "candidate@example.test",
      role: "candidate",
    },
    access_token: "new-jwt",
    token_type: "bearer",
  })
})

describe("login flow after a protected profile route", () => {
  it("announces expiry and returns to profile after signing in", async () => {
    renderLogin({ sessionExpired: true, from: "/profile" })
    expect(screen.getByRole("alert").textContent).toMatch(/session expired/i)
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "candidate@example.test" } })
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "password" } })
    fireEvent.click(screen.getByRole("button", { name: "Login" }))
    expect(await screen.findByText("Profile destination")).toBeTruthy()
    expect(loginUser).toHaveBeenCalledWith("candidate@example.test", "password")
    expect(localStorage.getItem("access_token")).toBe("new-jwt")
  })

  it("preserves the original post-login upload destination with no return path", async () => {
    renderLogin()
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "candidate@example.test" } })
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "password" } })
    fireEvent.click(screen.getByRole("button", { name: "Login" }))
    await waitFor(() => expect(screen.getByText("Upload destination")).toBeTruthy())
  })

  it("routes a recruiter to the recruiter workspace instead of a candidate route", async () => {
    loginUser.mockResolvedValueOnce({
      message: "Login successful.",
      user: {
        user_id: 9,
        name: "Riley Recruiter",
        email: "recruiter@example.test",
        role: "recruiter",
      },
      access_token: "recruiter-jwt",
      token_type: "bearer",
    })
    renderLogin({ from: "/profile" })
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "recruiter@example.test" } })
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "password" } })
    fireEvent.click(screen.getByRole("button", { name: "Login" }))

    expect(await screen.findByText("Recruiter destination")).toBeTruthy()
    expect(screen.queryByText("Profile destination")).toBeNull()
    expect(getStoredUser()).toMatchObject({ role: "recruiter" })
  })

  it("stores the signed-in user's identity and authoritative role", async () => {
    renderLogin()
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "candidate@example.test" } })
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "password" } })
    fireEvent.click(screen.getByRole("button", { name: "Login" }))
    await waitFor(() => expect(localStorage.getItem("access_token")).toBe("new-jwt"))
    expect(getStoredUser()).toEqual({
      user_id: 7,
      name: "Candidate",
      email: "candidate@example.test",
      role: "candidate",
    })
  })
})
