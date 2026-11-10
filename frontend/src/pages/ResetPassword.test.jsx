import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import ResetPassword from "./ResetPassword"
import { confirmPasswordReset } from "../services/api"

vi.mock("../services/api", () => ({ confirmPasswordReset: vi.fn() }))

function renderReset() {
  return render(<MemoryRouter initialEntries={["/reset-password?token=one-time-token-value-12345678901"]}>
    <Routes>
      <Route path="/reset-password" element={<ResetPassword />} />
      <Route path="/login" element={<p>Password reset complete</p>} />
    </Routes>
  </MemoryRouter>)
}

describe("ResetPassword", () => {
  beforeEach(() => { vi.resetAllMocks() })
  it("rejects mismatched passwords before calling the API", async () => {
    renderReset()
    fireEvent.change(screen.getByLabelText("New password"), { target: { value: "New@Password123" } })
    fireEvent.change(screen.getByLabelText("Confirm new password"), { target: { value: "Different@Password123" } })
    fireEvent.click(screen.getByRole("button", { name: "Update password" }))
    expect(await screen.findByRole("alert")).toHaveTextContent(/do not match/i)
    expect(confirmPasswordReset).not.toHaveBeenCalled()
  })
  it("submits the one-time token and routes to login after success", async () => {
    confirmPasswordReset.mockResolvedValue({ message: "Password updated." })
    renderReset()
    fireEvent.change(screen.getByLabelText("New password"), { target: { value: "New@Password123" } })
    fireEvent.change(screen.getByLabelText("Confirm new password"), { target: { value: "New@Password123" } })
    fireEvent.click(screen.getByRole("button", { name: "Update password" }))
    await waitFor(() => expect(screen.getByText("Password reset complete")).toBeInTheDocument())
    expect(confirmPasswordReset).toHaveBeenCalledWith("one-time-token-value-12345678901", "New@Password123")
  })
})
