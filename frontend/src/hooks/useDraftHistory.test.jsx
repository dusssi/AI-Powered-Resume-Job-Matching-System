import { act, renderHook } from "@testing-library/react"
import { expect, it } from "vitest"
import useDraftHistory from "./useDraftHistory"
it("undoes generated content and its confirmation atomically", () => {
  const { result } = renderHook(() => useDraftHistory())
  const fact = { text: "Reviewed synthesis", section: "Summary", confirmed: true }
  act(() => result.current.resetSections(["original"]))
  act(() => result.current.applyGeneration(["synthesis"], [fact]))
  expect(result.current.confirmedFacts).toEqual([fact])
  act(() => result.current.undo())
  expect(result.current.sections).toEqual(["original"])
  expect(result.current.confirmedFacts).toEqual([])
  act(() => result.current.redo())
  expect(result.current.sections).toEqual(["synthesis"])
  expect(result.current.confirmedFacts).toEqual([fact])
})
it("undoes/redoes edits and clears history between sources", () => {
  const { result } = renderHook(() => useDraftHistory())
  act(() => result.current.resetSections(["original"]))
  act(() => result.current.setSections(["improved"]))
  act(() => result.current.undo())
  expect(result.current.sections).toEqual(["original"])
  act(() => result.current.redo())
  expect(result.current.sections).toEqual(["improved"])
  act(() => result.current.resetSections(["new resume"]))
  expect(result.current.canUndo).toBe(false)
})

it("records content and template design in one ordered undo history", () => {
  const { result } = renderHook(() => useDraftHistory({ accent: "111111", hidden_sections: [] }, "classic"))
  act(() => result.current.resetSections(["original"]))
  act(() => result.current.changeDesign("modern", { accent: "222222", hidden_sections: ["Skills"] }))
  act(() => result.current.setSections(["edited"]))
  act(() => result.current.undo())
  expect(result.current.sections).toEqual(["original"])
  expect(result.current.templateId).toBe("modern")
  act(() => result.current.undo())
  expect(result.current.templateId).toBe("classic")
  expect(result.current.design.hidden_sections).toEqual([])
  act(() => result.current.redo())
  expect(result.current.design.accent).toBe("222222")
  act(() => result.current.resetSections(["another source"]))
  expect(result.current.canUndo).toBe(false)
  expect(result.current.canRedo).toBe(false)
})

it("invalidates applied AI confirmation when its claim is edited and restores it with undo", () => {
  const design = { accent: "123456", section_order: ["Professional Summary"] }
  const { result } = renderHook(() => useDraftHistory(design, "executive_blue"))
  const fact = {
    text: "Python engineer delivering APIs.",
    section: "Professional Summary",
    confirmed: true,
    origin: "ai_review",
  }
  const sections = [{
    heading: "Professional Summary",
    items: [{ text: fact.text, support_status: "user_confirmed" }],
  }]
  act(() => result.current.applyGeneration(sections, [fact]))
  expect(result.current.confirmedFacts).toEqual([fact])
  expect(result.current.design).toEqual(design)
  act(() => result.current.setSections(current => current.map(section => ({
    ...section,
    items: section.items.map(item => ({ ...item, text: "Python engineer leading a team." })),
  }))))
  expect(result.current.confirmedFacts).toEqual([])
  act(() => result.current.undo())
  expect(result.current.sections).toEqual(sections)
  expect(result.current.confirmedFacts).toEqual([fact])
})

it("keeps structured resume header edits in atomic undo and redo history", () => {
  const { result } = renderHook(() => useDraftHistory())
  const original = { name: "Original Candidate", contact_lines: ["old@example.test"] }
  const revised = { name: "Updated Candidate", contact_lines: ["new@example.test"] }
  act(() => result.current.resetSections(["draft"], undefined, original))
  act(() => result.current.setHeader(revised))
  expect(result.current.header).toEqual(revised)
  act(() => result.current.undo())
  expect(result.current.header).toEqual(original)
  act(() => result.current.redo())
  expect(result.current.header).toEqual(revised)
})
