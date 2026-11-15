import { describe, expect, it } from "vitest"
import { render, screen } from "@testing-library/react"
import Markdown from "./Markdown"
import { parseMarkdown } from "../utils/markdown"

describe("Markdown renderer", () => {
  it("renders headings, lists, code and emphasis", () => {
    render(
      <Markdown text={[
        "# Strengths",
        "",
        "You are **strong** in *Python* and `SQL`.",
        "",
        "- Python APIs",
        "- SQL reporting",
        "",
        "1. Update the resume",
        "2. Re-run matching",
        "",
        "```python",
        "print('ok')",
        "```",
      ].join("\n")} />,
    )

    expect(screen.getByRole("heading", { name: "Strengths" })).toBeTruthy()
    expect(screen.getByText("strong").tagName).toBe("STRONG")
    expect(screen.getByText("Python").tagName).toBe("EM")
    expect(screen.getByText("SQL").tagName).toBe("CODE")
    expect(screen.getAllByRole("listitem")).toHaveLength(4)
    expect(screen.getByText("Python APIs")).toBeTruthy()
    expect(screen.getByText("Update the resume").closest("ol")).toBeTruthy()
    expect(screen.getByText("print('ok')")).toBeTruthy()
  })

  it("only renders http(s) links and adds safe rel attributes", () => {
    render(<Markdown text="See [docs](https://example.test/docs) and [bad](javascript:alert(1))." />)
    const link = screen.getByRole("link", { name: "docs" })
    expect(link.getAttribute("href")).toBe("https://example.test/docs")
    expect(link.getAttribute("rel")).toBe("noopener noreferrer")
    expect(link.getAttribute("target")).toBe("_blank")
    expect(screen.queryByRole("link", { name: "bad" })).toBeNull()
  })

  it("never injects raw HTML", () => {
    render(<Markdown text={'<img src=x onerror="alert(1)"> **safe**'} />)
    expect(document.querySelector("img")).toBeNull()
    expect(screen.getByText("safe").tagName).toBe("STRONG")
  })

  it("keeps paragraph spacing between blocks", () => {
    render(<Markdown text={"First line\n\nSecond paragraph"} />)
    const paragraphs = document.querySelectorAll(".copilot-paragraph")
    expect(paragraphs).toHaveLength(2)
    expect(paragraphs[0].textContent).toBe("First line")
  })

  it("treats an empty message as nothing", () => {
    expect(parseMarkdown("")).toHaveLength(0)
    expect(parseMarkdown(undefined)).toHaveLength(0)
  })
})
