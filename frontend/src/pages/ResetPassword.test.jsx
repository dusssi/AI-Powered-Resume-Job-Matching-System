import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom"
import ResetPassword from "./ResetPassword"
import { confirmPasswordReset } from "../services/api"

vi.mock("../services/api", () => ({ confirmPasswordReset: vi.fn() }))

function LocationProbe() {
  const location = useLocation()
  return <output data-testid="current-location">{location.pathname}{location.search}{location.hash}</output>
}

function renderReset(initialEntry = "/reset-password#token=one-time-token-value-12345678901") {
  return render(<MemoryRouter initialEntries={[initialEntry]}>
    <Routes>
      <Route path="/reset-password" element={<ResetPassword />} />
      <Route path="/login" element={<p>Password reset complete</p>} />
    </Routes>
    <LocationProbe />
  </MemoryRouter>)
}

describe("ResetPassword", () => {
  beforeEach(() => { vi.resetAllMocks() })
  it("rejects mismatched passwords before calling the API", async () => {
    renderReset()
    await waitFor(() => expect(screen.getByTestId("current-location").textContent).toBe("/reset-password"))
    fireEvent.change(screen.getByLabelText("New password"), { target: { value: "New@Password123" } })
    fireEvent.change(screen.getByLabelText("Confirm new password"), { target: { value: "Different@Password123" } })
    fireEvent.click(screen.getByRole("button", { name: "Update password" }))
    expect((await screen.findByRole("alert")).textContent).toMatch(/do not match/i)
    expect(confirmPasswordReset).not.toHaveBeenCalled()
  })

  it("continues to accept previously issued query-string reset links", async () => {
    confirmPasswordReset.mockResolvedValue({ message: "Password updated." })
    renderReset("/reset-password?token=legacy-token-value-12345678901")
    await waitFor(() => expect(screen.getByTestId("current-location").textContent).toBe("/reset-password"))
    fireEvent.change(screen.getByLabelText("New password"), { target: { value: "New@Password123" } })
    fireEvent.change(screen.getByLabelText("Confirm new password"), { target: { value: "New@Password123" } })
    fireEvent.click(screen.getByRole("button", { name: "Update password" }))
    await waitFor(() => expect(screen.getByText("Password reset complete")).toBeTruthy())
    expect(confirmPasswordReset).toHaveBeenCalledWith("legacy-token-value-12345678901", "New@Password123")
  })
  it("submits the one-time token and routes to login after success", async () => {
    confirmPasswordReset.mockResolvedValue({ message: "Password updated." })
    renderReset()
    fireEvent.change(screen.getByLabelText("New password"), { target: { value: "New@Password123" } })
    fireEvent.change(screen.getByLabelText("Confirm new password"), { target: { value: "New@Password123" } })
    fireEvent.click(screen.getByRole("button", { name: "Update password" }))
    await waitFor(() => expect(screen.getByText("Password reset complete")).toBeTruthy())
    expect(confirmPasswordReset).toHaveBeenCalledWith("one-time-token-value-12345678901", "New@Password123")
  })
})
