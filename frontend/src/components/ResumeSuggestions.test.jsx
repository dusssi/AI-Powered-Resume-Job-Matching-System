import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { expect, it, vi } from "vitest"
import ResumeSuggestions from "./ResumeSuggestions"
import { requestResumeSuggestions } from "../services/api"
vi.mock("../services/api", () => ({ requestResumeSuggestions: vi.fn() }))
it("compares evidence and requires explicit acceptance", async () => {
  const onAccept = vi.fn()
  requestResumeSuggestions.mockResolvedValue({ suggestions: [{ id: "0:0", original: "Built APIs.", improved: "Developed APIs.", evidence: "Built APIs.", section: "Experience", reason: "Relevant" }], rejected_count: 0 })
  render(<ResumeSuggestions context={{}} sections={[{ heading: "Experience", items: [{ text: "Built APIs." }] }]} onAccept={onAccept} />)
  fireEvent.click(screen.getByText("Generate AI suggestions"))
  await screen.findByText("Accept suggestion")
  expect(onAccept).not.toHaveBeenCalled()
  fireEvent.click(screen.getByText("Accept suggestion"))
  await waitFor(() => expect(onAccept).toHaveBeenCalledWith(0, 0, "Developed APIs."))
})

it("rejects an optional improvement without changing the draft", async () => {
  const onAccept = vi.fn()
  requestResumeSuggestions.mockResolvedValue({ suggestions: [{ id: "0:0", original: "Built APIs.", improved: "Developed APIs.", evidence: "Built APIs.", section: "Experience" }], rejected_count: 0 })
  render(<ResumeSuggestions context={{}} sections={[{ heading: "Experience", items: [{ text: "Built APIs." }] }]} onAccept={onAccept} />)
  fireEvent.click(screen.getByText("Generate AI suggestions"))
  fireEvent.click(await screen.findByText("Reject suggestion"))
  expect(screen.getByText(/1 validated suggestions/)).toBeTruthy()
  expect(screen.getByText(/original retained/)).toBeTruthy()
  expect(onAccept).not.toHaveBeenCalled()
})

it("keeps source text when the provider fails", async () => {
  const onAccept = vi.fn()
  requestResumeSuggestions.mockRejectedValue(new Error("Provider unavailable"))
  render(<ResumeSuggestions context={{}} sections={[]} onAccept={onAccept} />)
  fireEvent.click(screen.getByText("Generate AI suggestions"))
  expect((await screen.findByRole("alert")).textContent).toContain("Provider unavailable")
  expect(onAccept).not.toHaveBeenCalled()
})

it('requires acceptance before moving complete sections', async () => {
  const onReorder=vi.fn()
  const sections=[{heading:'Skills',items:[{text:'Python'}]},{heading:'Experience',items:[{text:'Built APIs.'}]}]
  requestResumeSuggestions.mockResolvedValue({suggestions:[],rejected_count:0,organization:{original:['Skills','Experience'],proposed:['Experience','Skills'],reason:'Target relevance'}})
  render(<ResumeSuggestions context={{}} sections={sections} onAccept={vi.fn()} onReorder={onReorder} />)
  fireEvent.click(screen.getByText('Generate AI suggestions'))
  await screen.findByText('Accept section order')
  expect(onReorder).not.toHaveBeenCalled()
  fireEvent.click(screen.getByText('Accept section order'))
  expect(onReorder).toHaveBeenCalledWith([sections[1],sections[0]])
})
