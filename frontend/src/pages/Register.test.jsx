import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import Register from "./Register"

const { signUp } = vi.hoisted(() => ({ signUp: vi.fn() }))
vi.mock("../services/supabase", () => ({
  supabase: null,
  requireSupabase: () => ({ auth: { signUp } }),
}))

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
  signUp.mockResolvedValue({ data: { session: null }, error: null })
})

function fillRequiredFields() {
  fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "Taylor Candidate" } })
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: "taylor@example.test" } })
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "secret123" } })
  fireEvent.change(screen.getByLabelText("Confirm password"), { target: { value: "secret123" } })
}

describe("Supabase registration", () => {
  it("signs up with the name metadata and requires email confirmation", async () => {
    renderRegister()
    fillRequiredFields()
    fireEvent.click(screen.getByRole("button", { name: "Create account" }))
    await waitFor(() => expect(signUp).toHaveBeenCalledWith(expect.objectContaining({
      email: "taylor@example.test",
      password: "secret123",
      options: expect.objectContaining({ data: { name: "Taylor Candidate" } }),
    })))
    expect((await screen.findByRole("status")).textContent).toMatch(/check your inbox and verify your email/i)
  })

  it("does not submit if password confirmation differs", async () => {
    renderRegister()
    fillRequiredFields()
    fireEvent.change(screen.getByLabelText("Confirm password"), { target: { value: "different123" } })
    fireEvent.click(screen.getByRole("button", { name: "Create account" }))
    expect((await screen.findByRole("alert")).textContent).toMatch("Passwords do not match.")
    expect(signUp).not.toHaveBeenCalled()
  })

  it("shows Supabase signup errors accessibly", async () => {
    signUp.mockResolvedValueOnce({ data: {}, error: new Error("Email already registered") })
    renderRegister()
    fillRequiredFields()
    fireEvent.click(screen.getByRole("button", { name: "Create account" }))
    expect((await screen.findByRole("alert")).textContent).toMatch("Email already registered")
  })
})
