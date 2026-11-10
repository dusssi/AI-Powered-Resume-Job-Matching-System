import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"
import PageHeader from "./PageHeader"

describe("PageHeader", () => {
  it("renders a page title, description and actions", () => {
    render(<PageHeader eyebrow="Workspace" title="Candidate dashboard" description="Manage your career profile." actions={<button type="button">Refresh</button>} />)
    expect(screen.getByRole("heading", { name: "Candidate dashboard" })).toBeInTheDocument()
    expect(screen.getByText("Manage your career profile.")).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Refresh" })).toBeInTheDocument()
  })
})
