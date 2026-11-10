import { fireEvent, render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"
import ActivityFeed from "./ActivityFeed"

describe("ActivityFeed", () => {
  it("renders only supplied persisted activity", () => {
    render(<ActivityFeed items={[{ id: "1", title: "Application moved to interview", description: "Backend Engineer", timestamp: "2026-11-10T10:00:00Z" }]} />)
    expect(screen.getByText("Application moved to interview")).toBeTruthy()
    expect(screen.getByText("Backend Engineer")).toBeTruthy()
  })
  it("renders a retry action for a loading error", () => {
    const onRetry = vi.fn()
    render(<ActivityFeed error="Unable to load activity." onRetry={onRetry} />)
    expect(screen.getByRole("alert").textContent).toMatch(/unable to load/i)
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))
    expect(onRetry).toHaveBeenCalledOnce()
  })
})
