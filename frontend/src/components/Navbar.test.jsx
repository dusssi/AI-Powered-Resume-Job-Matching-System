import { describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"
import Navbar from "./Navbar"
import { AuthContext } from "../context/authContext"

function renderNavbar(path, role = "candidate") {
  return render(
    <AuthContext.Provider value={{
      isAuthenticated: true,
      user: { name: role === "candidate" ? "Candidate" : "Recruiter", email: "user@example.test", role },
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

  it("provides a collapsed mobile menu with an accurate expanded state", () => {
    renderNavbar("/dashboard")
    const toggle = screen.getByRole("button", { name: "Open navigation menu" })
    expect(toggle.getAttribute("aria-expanded")).toBe("false")
    expect(document.getElementById("primary-navigation-links").className).toContain("hidden")
    fireEvent.click(toggle)
    expect(screen.getByRole("button", { name: "Close navigation menu" }).getAttribute("aria-expanded")).toBe("true")
    expect(document.getElementById("primary-navigation-links").className).toContain("flex")
  })

  it("closes the mobile menu after a navigation choice", () => {
    renderNavbar("/dashboard")
    fireEvent.click(screen.getByRole("button", { name: "Open navigation menu" }))
    fireEvent.click(screen.getByRole("link", { name: "Applications" }))
    expect(screen.getByRole("button", { name: "Open navigation menu" }).getAttribute("aria-expanded")).toBe("false")
  })

  it("closes the menu when Escape is pressed from a navigation link", () => {
    renderNavbar("/dashboard")
    fireEvent.click(screen.getByRole("button", { name: "Open navigation menu" }))
    fireEvent.keyDown(screen.getByRole("link", { name: "Applications" }), { key: "Escape" })
    expect(screen.getByRole("button", { name: "Open navigation menu" }).getAttribute("aria-expanded")).toBe("false")
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "Open navigation menu" }))
  })

  it("closes the menu when Escape is pressed while the toggle has focus", () => {
    renderNavbar("/dashboard")
    const toggle = screen.getByRole("button", { name: "Open navigation menu" })
    fireEvent.click(toggle)
    fireEvent.keyDown(screen.getByRole("button", { name: "Close navigation menu" }), { key: "Escape" })
    expect(screen.getByRole("button", { name: "Open navigation menu" }).getAttribute("aria-expanded")).toBe("false")
  })

  it("shows recruiter navigation rather than candidate-only destinations", () => {
    renderNavbar("/recruiter", "recruiter")
    expect(screen.getByRole("link", { name: "Workspace" })).toBeTruthy()
    expect(screen.queryByRole("link", { name: "Applications" })).toBeNull()
  })
})
