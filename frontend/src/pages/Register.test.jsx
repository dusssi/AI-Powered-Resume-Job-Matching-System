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
    fireEvent.click(screen.getByRole("button", { name: "Create account" }))
    await waitFor(() => expect(registerUser).toHaveBeenCalledWith({
      name: "Taylor Candidate",
      email: "taylor@example.test",
      password: "secret123",
      role: "recruiter",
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
})
