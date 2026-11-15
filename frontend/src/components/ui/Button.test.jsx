import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"
import Button from "./Button"

describe("Button touch target", () => {
  it("keeps even small buttons at least 44px in both dimensions", () => {
    render(<Button size="sm">Save</Button>)
    const button = screen.getByRole("button", { name: "Save" })
    expect(button.className).toContain("min-h-11")
    expect(button.className).toContain("min-w-11")
  })
})
