import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import Login from "./Login"
import { loginUser } from "../services/api"

vi.mock("../services/api", () => ({ loginUser: vi.fn() }))

function renderLogin(state) {
  return render(<MemoryRouter initialEntries={[{ pathname: "/login", state }]}>
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/profile" element={<p>Profile destination</p>} />
      <Route path="/upload-resume" element={<p>Upload destination</p>} />
    </Routes>
  </MemoryRouter>)
}

beforeEach(() => {
  vi.resetAllMocks()
  loginUser.mockResolvedValue({
    access_token: "new-jwt", user_id: 7, name: "Candidate", email: "candidate@example.test",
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
})
