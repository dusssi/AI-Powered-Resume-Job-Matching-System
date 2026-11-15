import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"
import Settings from "./Settings"
import { MotionProvider } from "../context/MotionProvider"
import { MOTION_STORAGE_KEY } from "../services/motionService"

const logout = vi.fn()

vi.mock("../context/authContext", () => ({
  useAuth: () => ({
    user: { user_id: 5, name: "Ada Lovelace", email: "ada@example.test", role: "candidate" },
    logout,
  }),
}))

function renderSettings() {
  return render(
    <MemoryRouter initialEntries={["/settings"]}>
      <MotionProvider>
        <Settings />
      </MotionProvider>
    </MemoryRouter>
  )
}

beforeEach(() => {
  localStorage.clear()
  document.documentElement.removeAttribute("data-motion")
  logout.mockReset()
})

describe("settings", () => {
  it("shows the signed-in account details", () => {
    renderSettings()
    expect(screen.getByText("ada@example.test")).toBeTruthy()
    expect(screen.getByText("Ada Lovelace")).toBeTruthy()
  })

  it("turns animations off and persists the preference", () => {
    renderSettings()
    const toggle = screen.getByRole("switch", { name: /interface animations/i })
    expect(toggle.getAttribute("aria-checked")).toBe("true")

    fireEvent.click(toggle)

    expect(toggle.getAttribute("aria-checked")).toBe("false")
    expect(localStorage.getItem(MOTION_STORAGE_KEY)).toBe("off")
    expect(document.documentElement.getAttribute("data-motion")).toBe("off")
  })

  it("restores a stored preference on load and across reloads", () => {
    localStorage.setItem(MOTION_STORAGE_KEY, "off")
    renderSettings()

    expect(document.documentElement.getAttribute("data-motion")).toBe("off")
    expect(
      screen.getByRole("switch", { name: /interface animations/i }).getAttribute("aria-checked"),
    ).toBe("false")
    expect(screen.getByRole("radio", { name: /animations off/i }).checked).toBe(true)
  })

  it("lets the user choose the explicit motion preference", () => {
    renderSettings()
    fireEvent.click(screen.getByRole("radio", { name: /animations on/i }))

    expect(localStorage.getItem(MOTION_STORAGE_KEY)).toBe("on")
    expect(document.documentElement.getAttribute("data-motion")).toBe("on")
    expect(screen.getByRole("radio", { name: /animations on/i }).checked).toBe(true)
  })

  it("signs the user out from settings", () => {
    renderSettings()
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }))
    expect(logout).toHaveBeenCalledTimes(1)
  })
})
