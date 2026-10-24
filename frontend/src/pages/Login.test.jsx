import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { AuthProvider } from "../context/AuthProvider"
import Login from "./Login"
import { bootstrapSupabaseUser } from "../services/api"
import { getStoredUser } from "../services/authService"

const { signInWithPassword } = vi.hoisted(() => ({ signInWithPassword: vi.fn() }))
vi.mock("../services/supabase", () => ({
  supabase: null,
  requireSupabase: () => ({ auth: { signInWithPassword } }),
}))
vi.mock("../services/api", () => ({ bootstrapSupabaseUser: vi.fn() }))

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
  localStorage.clear()
  signInWithPassword.mockResolvedValue({
    data: { session: { access_token: "new-jwt" }, user: { user_metadata: { name: "Candidate" } } },
    error: null,
  })
  bootstrapSupabaseUser.mockResolvedValue({
    user_id: 7, name: "Candidate", email: "candidate@example.test", role: "candidate",
  })
})

describe("Supabase login flow", () => {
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
    expect(signInWithPassword).toHaveBeenCalledWith({ email: "candidate@example.test", password: "password" })
    expect(localStorage.getItem("access_token")).toBe("new-jwt")
  })

  it("uses upload as the default candidate destination", async () => {
    renderLogin()
    await fillLogin()
    await waitFor(() => expect(screen.getByText("Upload destination")).toBeTruthy())
  })

  it("routes a recruiter to the recruiter workspace", async () => {
    signInWithPassword.mockResolvedValueOnce({
      data: { session: { access_token: "recruiter-jwt" }, user: { user_metadata: { name: "Riley Recruiter" } } },
      error: null,
    })
    bootstrapSupabaseUser.mockResolvedValueOnce({
      user_id: 9, name: "Riley Recruiter", email: "recruiter@example.test", role: "recruiter",
    })
    renderLogin({ from: "/profile" })
    await fillLogin("recruiter@example.test")
    expect(await screen.findByText("Recruiter destination")).toBeTruthy()
    expect(screen.queryByText("Profile destination")).toBeNull()
    expect(getStoredUser()).toMatchObject({ role: "recruiter" })
  })

  it("shows Supabase errors without storing an authenticated session", async () => {
    signInWithPassword.mockResolvedValueOnce({ data: { session: null }, error: new Error("Invalid login credentials") })
    renderLogin()
    await fillLogin()
    expect((await screen.findByRole("alert")).textContent).toMatch("Invalid login credentials")
    expect(localStorage.getItem("access_token")).toBeNull()
  })
})
