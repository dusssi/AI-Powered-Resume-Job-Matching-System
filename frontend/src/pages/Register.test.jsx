import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import Register from "./Register"
import { registerUser } from "../services/api"

vi.mock("../services/api", () => ({ registerUser: vi.fn() }))

function renderRegister() {
  return render(
    <MemoryRouter initialEntries={["/register"]}>
      <Routes>
        <Route path="/register" element={<Register />} />
        <Route path="/login" element={<p>Login destination</p>} />
      </Routes>
    </MemoryRouter>
  )
}

beforeEach(() => {
  vi.clearAllMocks()
  registerUser.mockResolvedValue({ message: "Account created." })
})

function fillRequiredFields() {
  fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "Taylor Candidate" } })
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: "taylor@example.test" } })
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "secret123" } })
  fireEvent.change(screen.getByLabelText("Confirm password"), { target: { value: "secret123" } })
}

describe("Local registration", () => {
  it("registers the name, email, password, and selected role", async () => {
    renderRegister()
    fillRequiredFields()
    fireEvent.change(screen.getByLabelText("Account type"), { target: { value: "recruiter" } })
    fireEvent.change(screen.getByLabelText("Recruiter invitation"), { target: { value: "test-invitation" } })
    fireEvent.click(screen.getByRole("button", { name: "Create account" }))
    await waitFor(() => expect(registerUser).toHaveBeenCalledWith({
      name: "Taylor Candidate",
      email: "taylor@example.test",
      password: "secret123",
      role: "recruiter",
      recruiterInvitation: "test-invitation",
    }))
    expect((await screen.findByRole("status")).textContent).toMatch(/account created/i)
  })

  it("does not submit if password confirmation differs", async () => {
    renderRegister()
    fillRequiredFields()
    fireEvent.change(screen.getByLabelText("Confirm password"), { target: { value: "different123" } })
    fireEvent.click(screen.getByRole("button", { name: "Create account" }))
    expect((await screen.findByRole("alert")).textContent).toMatch("Passwords do not match.")
    expect(registerUser).not.toHaveBeenCalled()
  })

  it("shows registration errors accessibly", async () => {
    registerUser.mockRejectedValueOnce(new Error("An account with this email already exists."))
    renderRegister()
    fillRequiredFields()
    fireEvent.click(screen.getByRole("button", { name: "Create account" }))
    expect((await screen.findByRole("alert")).textContent).toMatch("An account with this email already exists.")
  })

  it("blocks submission and states the password requirement when too short", async () => {
    renderRegister()
    fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "Taylor" } })
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "taylor@example.test" } })
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "short" } })
    fireEvent.change(screen.getByLabelText("Confirm password"), { target: { value: "short" } })

    expect((await screen.findByRole("alert")).textContent).toMatch(
      /at least 8 characters/i,
    )
    fireEvent.click(screen.getByRole("button", { name: "Create account" }))
    expect(registerUser).not.toHaveBeenCalled()
  })

  it("creates no session and hands the user to sign-in", async () => {
    localStorage.clear()
    renderRegister()
    fillRequiredFields()
    fireEvent.click(screen.getByRole("button", { name: "Create account" }))

    expect((await screen.findByRole("status")).textContent).toMatch(/account created/i)
    // Registration never authenticates: no token, no stored user.
    expect(localStorage.getItem("access_token")).toBeNull()
    expect(localStorage.getItem("user")).toBeNull()

    fireEvent.click(screen.getByRole("button", { name: "Continue to sign in" }))
    expect(await screen.findByText("Login destination")).toBeTruthy()
  })

  it("prevents duplicate registrations", async () => {
    let resolveRegistration
    registerUser.mockImplementationOnce(
      () => new Promise((resolve) => { resolveRegistration = resolve }),
    )
    renderRegister()
    fillRequiredFields()

    fireEvent.click(screen.getByRole("button", { name: "Create account" }))
    fireEvent.click(screen.getByRole("button", { name: /Creating account/ }))

    await waitFor(() => expect(registerUser).toHaveBeenCalledTimes(1))
    resolveRegistration({ message: "Account created." })
    expect((await screen.findByRole("status")).textContent).toMatch(/account created/i)
    expect(registerUser).toHaveBeenCalledTimes(1)
  })
})
