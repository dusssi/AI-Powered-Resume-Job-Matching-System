import { describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"
import Navbar from "./Navbar"
import { AuthContext } from "../context/authContext"

function renderNavbar(path) {
  return render(
    <AuthContext.Provider value={{
      isAuthenticated: true,
      user: { name: "Candidate", email: "candidate@example.test", role: "candidate" },
      logout: vi.fn(),
    }}>
      <MemoryRouter initialEntries={[path]}>
        <Navbar />
        <main id="profile-main" tabIndex={-1}>Profile content</main>
      </MemoryRouter>
    </AuthContext.Provider>,
  )
}

describe("Navbar accessibility", () => {
  it("provides a visible-on-focus skip link that focuses the profile main landmark", () => {
    renderNavbar("/profile")

    const skipLink = screen.getByRole("link", { name: "Skip to profile content" })
    const main = document.getElementById("profile-main")

    expect(skipLink.getAttribute("href")).toBe("#profile-main")
    expect(skipLink.className).toContain("focus:not-sr-only")
    expect(main.tabIndex).toBe(-1)
    fireEvent.click(skipLink)
    expect(document.activeElement).toBe(main)
  })

  it("uses a labelled semantic navigation landmark and no generic aria label", () => {
    renderNavbar("/profile")

    expect(screen.getByRole("navigation", { name: "Primary navigation" })).toBeTruthy()
    expect(document.querySelector('[aria-label="Application"]')).toBeNull()
  })

  it("does not expose a skip link whose target is absent on unrelated routes", () => {
    renderNavbar("/dashboard")

    expect(screen.queryByRole("link", { name: "Skip to profile content" })).toBeNull()
  })
})
