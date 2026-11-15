import { describe, expect, it } from "vitest"
import { render, screen } from "@testing-library/react"
import Select from "./Select"

function classesOf(select) {
  return select.className.split(" ")
}

const option = <option>Candidate</option>

describe("Select class merging", () => {
  it("keeps the surface colour next to the decorative chevron", () => {
    render(<Select aria-label="Account type">{option}</Select>)
    const classes = classesOf(screen.getByRole("combobox", { name: "Account type" }))

    expect(classes).toContain("bg-white")
    expect(classes).toContain("select-chevron")
    expect(classes).toContain("appearance-none")
  })

  it("keeps the chevron while a caller overrides sizing", () => {
    render(
      <Select aria-label="Role" className="pr-10">
        {option}
      </Select>,
    )
    const classes = classesOf(screen.getByRole("combobox", { name: "Role" }))

    expect(classes).toContain("pr-10")
    expect(classes).not.toContain("pr-8")
    expect(classes).toContain("select-chevron")
  })

  it("keeps the chevron while a caller overrides the surface", () => {
    render(
      <Select aria-label="Filter" className="bg-ink-50">
        {option}
      </Select>,
    )
    const classes = classesOf(screen.getByRole("combobox", { name: "Filter" }))

    expect(classes).toContain("bg-ink-50")
    expect(classes).not.toContain("bg-white")
    expect(classes).toContain("select-chevron")
  })

  it("flags an invalid select for assistive tech and colour", () => {
    render(
      <Select aria-label="Account type" invalid>
        {option}
      </Select>,
    )
    const select = screen.getByRole("combobox", { name: "Account type" })

    expect(select.getAttribute("aria-invalid")).toBe("true")
    expect(classesOf(select)).toContain("border-rose-300")
    expect(classesOf(select)).not.toContain("border-ink-300")
  })
})
