import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { AuthProvider } from "../context/AuthProvider"
import Login from "./Login"
import { getCurrentUser, loginUser } from "../services/api"
import { getStoredUser } from "../services/authService"

vi.mock("../services/api", () => ({ getCurrentUser: vi.fn(), loginUser: vi.fn() }))

function renderLogin(state) {
  return render(
    <MemoryRouter initialEntries={[{ pathname: "/login", state }]}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/profile" element={<p>Profile destination</p>} />
          <Route path="/dashboard" element={<p>Dashboard destination</p>} />
          <Route path="/upload-resume" element={<p>Upload destination</p>} />
          <Route path="/recruiter" element={<p>Recruiter destination</p>} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>
  )
}

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  getCurrentUser.mockResolvedValue(null)
  loginUser.mockResolvedValue({
    access_token: "new-jwt",
    user: {
    user_id: 7, name: "Candidate", email: "candidate@example.test", role: "candidate",
    },
  })
})

describe("Local login flow", () => {
  async function fillLogin(email = "candidate@example.test") {
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: email } })
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "password" } })
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }))
  }

  it("announces session expiry and returns to a safe requested candidate route", async () => {
    renderLogin({ sessionExpired: true, from: "/profile" })
    expect(screen.getByRole("alert").textContent).toMatch(/session expired/i)
    await fillLogin()
    expect(await screen.findByText("Profile destination")).toBeTruthy()
    expect(loginUser).toHaveBeenCalledWith({ email: "candidate@example.test", password: "password" })
    expect(localStorage.getItem("access_token")).toBe("new-jwt")
  })

  it("sends a candidate to the candidate dashboard by default", async () => {
    renderLogin()
    await fillLogin()
    await waitFor(() => expect(screen.getByText("Dashboard destination")).toBeTruthy())
  })

  it("toggles password visibility without losing the value", async () => {
    renderLogin()
    const password = screen.getByLabelText("Password")
    fireEvent.change(password, { target: { value: "secret-value" } })

    expect(password.getAttribute("type")).toBe("password")
    const toggle = screen.getByRole("button", { name: "Show password" })
    expect(toggle.getAttribute("aria-pressed")).toBe("false")

    fireEvent.click(toggle)

    const visible = screen.getByLabelText("Password")
    expect(visible.getAttribute("type")).toBe("text")
    expect(visible.value).toBe("secret-value")
    expect(screen.getByRole("button", { name: "Hide password" }).getAttribute("aria-pressed")).toBe("true")
  })

  it("prevents duplicate sign-in submissions", async () => {
    let resolveLogin
    loginUser.mockImplementationOnce(
      () => new Promise((resolve) => { resolveLogin = resolve }),
    )
    renderLogin()
    await fillLogin()

    const button = screen.getByRole("button", { name: /Signing in/ })
    fireEvent.click(button)
    fireEvent.click(button)

    await waitFor(() => expect(loginUser).toHaveBeenCalledTimes(1))
    resolveLogin({
      access_token: "new-jwt",
      user: { user_id: 7, name: "Candidate", email: "candidate@example.test", role: "candidate" },
    })
    expect(await screen.findByText("Dashboard destination")).toBeTruthy()
    expect(loginUser).toHaveBeenCalledTimes(1)
  })

  it("routes a recruiter to the recruiter workspace", async () => {
    loginUser.mockResolvedValueOnce({
      access_token: "recruiter-jwt",
      user: {
        user_id: 9, name: "Riley Recruiter", email: "recruiter@example.test", role: "recruiter",
      },
    })
    renderLogin({ from: "/profile" })
    await fillLogin("recruiter@example.test")
    expect(await screen.findByText("Recruiter destination")).toBeTruthy()
    expect(screen.queryByText("Profile destination")).toBeNull()
    expect(getStoredUser()).toMatchObject({ role: "recruiter" })
  })

  it("shows authentication errors without storing a session", async () => {
    loginUser.mockRejectedValueOnce(new Error("Invalid email or password."))
    renderLogin()
    await fillLogin()
    expect((await screen.findByRole("alert")).textContent).toMatch("Invalid email or password.")
    expect(localStorage.getItem("access_token")).toBeNull()
  })
})
