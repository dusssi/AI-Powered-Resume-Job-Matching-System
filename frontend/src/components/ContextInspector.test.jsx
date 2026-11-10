import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"
import ContextInspector from "./ContextInspector"

describe("ContextInspector", () => {
  it("shows the sources and limited details used by Copilot", () => {
    render(<ContextInspector toolCalls={1} sources={[{ tool_name: "get_resume_summary", label: "Your resume", status: "available", summary: "Read resume metadata.", details: ["Extracted skills: 4"] }]} />)
    expect(screen.getByText("Inspect data used (1 tool)")).toBeInTheDocument()
    expect(screen.getByText("Read resume metadata.")).toBeInTheDocument()
    expect(screen.getByText("Extracted skills: 4")).toBeInTheDocument()
  })
})
