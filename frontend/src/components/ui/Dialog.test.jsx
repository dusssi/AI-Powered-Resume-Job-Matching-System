import { render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"
import Dialog from "./Dialog"

describe("Dialog responsive layout", () => {
  it("keeps the entire panel scrollable in short viewports", () => {
    render(
      <Dialog open onClose={vi.fn()} title="A long job title" footer={<button>Apply</button>}>
        <p>Job description</p>
      </Dialog>,
    )

    const panel = screen.getByRole("dialog")
    expect(panel.className).toContain("overflow-y-auto")
    expect(panel.style.maxHeight).toContain("92dvh")
    expect(screen.getByText("Job description").parentElement.className).toContain("break-words")
    expect(screen.getByRole("heading", { name: "A long job title" }).className).not.toContain("truncate")
  })
})
