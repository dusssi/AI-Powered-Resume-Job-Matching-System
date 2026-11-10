import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { MemoryRouter } from "react-router-dom"
import ForgotPassword from "./ForgotPassword"
import { requestPasswordReset } from "../services/api"

vi.mock("../services/api", () => ({ requestPasswordReset: vi.fn() }))

describe("ForgotPassword", () => {
  beforeEach(() => { vi.resetAllMocks() })
  it("shows the same privacy-preserving confirmation after a successful request", async () => {
    requestPasswordReset.mockResolvedValue({ message: "If an account exists, a link will be sent." })
    render(<MemoryRouter><ForgotPassword /></MemoryRouter>)
    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "candidate@example.test" } })
    fireEvent.click(screen.getByRole("button", { name: "Send reset link" }))
    await waitFor(() => expect(screen.getByRole("status").textContent).toMatch(/if an account exists/i))
    expect(requestPasswordReset).toHaveBeenCalledWith("candidate@example.test")
  })
  it("shows provider configuration failures without claiming an email was sent", async () => {
    requestPasswordReset.mockRejectedValue(new Error("Password recovery email delivery is not configured."))
    render(<MemoryRouter><ForgotPassword /></MemoryRouter>)
    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "candidate@example.test" } })
    fireEvent.click(screen.getByRole("button", { name: "Send reset link" }))
    expect((await screen.findByRole("alert")).textContent).toMatch(/not configured/i)
  })
})
