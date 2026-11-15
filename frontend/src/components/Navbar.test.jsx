import { describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, within } from "@testing-library/react"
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

const drawer = () => within(document.getElementById("primary-navigation-drawer"))

describe("mobile navigation drawer", () => {
  it("opens with the candidate links and reports its expanded state", () => {
    renderNavbar("/dashboard")
    const trigger = screen.getByRole("button", { name: "Open navigation menu" })
    expect(trigger.getAttribute("aria-expanded")).toBe("false")
    expect(document.getElementById("primary-navigation-drawer")).toBeNull()

    fireEvent.click(trigger)

    expect(
      screen.getByRole("button", { name: "Close navigation menu" }).getAttribute("aria-expanded"),
    ).toBe("true")
    expect(drawer().getByRole("link", { name: "Resume AI Lab" })).toBeTruthy()
    expect(drawer().getByRole("link", { name: "Settings" })).toBeTruthy()
    // The complete menu must remain available at desktop breakpoints too.
    expect(trigger.className).not.toContain("lg:hidden")
    expect(document.getElementById("primary-navigation-drawer").parentElement.className).not.toContain("lg:hidden")
  })

  it("closes on Escape and returns focus to the trigger", () => {
    renderNavbar("/dashboard")
    const trigger = screen.getByRole("button", { name: "Open navigation menu" })
    fireEvent.click(trigger)

    fireEvent.keyDown(document, { key: "Escape" })

    expect(
      screen.getByRole("button", { name: "Open navigation menu" }).getAttribute("aria-expanded"),
    ).toBe("false")
    expect(document.activeElement).toBe(trigger)
  })

  it("closes when a drawer link is used", () => {
    renderNavbar("/dashboard")
    fireEvent.click(screen.getByRole("button", { name: "Open navigation menu" }))
    fireEvent.click(drawer().getByRole("link", { name: "Applications" }))

    expect(
      screen.getByRole("button", { name: "Open navigation menu" }).getAttribute("aria-expanded"),
    ).toBe("false")
  })
})
