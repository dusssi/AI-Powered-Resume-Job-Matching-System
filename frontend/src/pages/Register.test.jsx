import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import Register from "./Register"
import { registerUser } from "../services/api"

vi.mock("../services/api", () => ({
  registerUser: vi.fn(),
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
  registerUser.mockResolvedValue({ message: "Account created successfully." })
})

function fillRequiredFields() {
  fireEvent.change(screen.getByLabelText("Full Name"), {
    target: { value: "Taylor Candidate" },
  })
  fireEvent.change(screen.getByLabelText("Email"), {
    target: { value: "taylor@example.test" },
  })
  fireEvent.change(screen.getByLabelText("Password"), {
    target: { value: "secret123" },
  })
  fireEvent.change(screen.getByLabelText("Confirm Password"), {
    target: { value: "secret123" },
  })
}

describe("public role registration", () => {
  it("defaults to candidate and submits the selected role", async () => {
    renderRegister()
    fillRequiredFields()

    expect(screen.getByLabelText("I want to join as").value).toBe("candidate")
    fireEvent.click(screen.getByRole("button", { name: "Create Account" }))

    await waitFor(() => {
      expect(registerUser).toHaveBeenCalledWith(
        "Taylor Candidate",
        "taylor@example.test",
        "secret123",
        "candidate",
      )
    })
  })

  it("allows public recruiter registration when explicitly selected", async () => {
    renderRegister()
    fillRequiredFields()
    fireEvent.change(screen.getByLabelText("I want to join as"), {
      target: { value: "recruiter" },
    })
    fireEvent.click(screen.getByRole("button", { name: "Create Account" }))

    await waitFor(() => {
      expect(registerUser).toHaveBeenCalledWith(
        "Taylor Candidate",
        "taylor@example.test",
        "secret123",
        "recruiter",
      )
    })
  })

  it("does not submit if password confirmation differs", async () => {
    renderRegister()
    fillRequiredFields()
    fireEvent.change(screen.getByLabelText("Confirm Password"), {
      target: { value: "different123" },
    })
    fireEvent.click(screen.getByRole("button", { name: "Create Account" }))

    expect((await screen.findByRole("alert")).textContent).toContain("Passwords do not match.")
    expect(registerUser).not.toHaveBeenCalled()
  })
})
