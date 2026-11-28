import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { expect, it, vi } from "vitest"
import ResumeGenerator from "./ResumeGenerator"
import { generateOptimizedResume } from "../services/api"

vi.mock("../services/api", () => ({ generateOptimizedResume: vi.fn() }))

const context = {
  sourceResumeId: 1,
  inputMode: "source_resume",
  jobDescription: "Python and FastAPI backend developer needed.",
}
const semanticItem = {
  text: "Python backend developer building APIs.",
  original: "Built Python APIs.",
  evidence: [{ text: "Built Python APIs." }],
  requires_confirmation: true,
}
const proposal = {
  sections: [{ heading: "Professional Summary", items: [semanticItem] }],
  excluded: [],
  header: { name: "Synthetic" },
}

async function generate(result = proposal, onApply = vi.fn()) {
  generateOptimizedResume.mockResolvedValue(result)
  render(<ResumeGenerator context={context} sections={[]} onApply={onApply} />)
  fireEvent.click(screen.getByRole("button", { name: "Generate AI-Optimized Resume" }))
  const pendingCount = result.sections.flatMap(section => section.items)
    .filter(item => item.requires_confirmation).length
  await screen.findByText(`Pending factual confirmations: ${pendingCount}`)
  return onApply
}

it("shows the precise disabled reason, directs review and permits individual confirmation", async () => {
  const onApply = await generate()
  const evidence = screen.getByText("Original supporting evidence").closest("details")
  expect(evidence.open).toBe(false)
  expect(evidence.textContent).toContain(semanticItem.original)
  fireEvent.click(screen.getByText("Original supporting evidence"))
  expect(evidence.open).toBe(true)
  const apply = screen.getByRole("button", { name: "Apply reviewed changes" })
  expect(apply.disabled).toBe(true)
  expect(screen.getByText("Review and confirm the 1 pending factual confirmation before applying.")).toBeTruthy()
  fireEvent.click(screen.getByRole("button", { name: "Review pending confirmations (1)" }))
  const proposalCard = screen.getByLabelText(/I confirm every claim/).closest("article")
  expect(document.activeElement).toBe(proposalCard)
  fireEvent.click(screen.getByLabelText(/I confirm every claim/))
  expect(apply.disabled).toBe(false)
  fireEvent.click(apply)
  await waitFor(() => expect(onApply).toHaveBeenCalledWith(
    expect.any(Array),
    "",
    proposal.header,
  ))
})

it("groups confirmation only after showing each exact selected factual rewrite", async () => {
  const onApply = vi.fn()
  await generate({
    ...proposal,
    sections: [{
      heading: "Professional Summary",
      items: [
        semanticItem,
        { text: "Python APIs.", original: "Python APIs.", evidence: [], requires_confirmation: false },
      ],
    }],
  }, onApply)
  expect(screen.getByRole("region", { name: "Pending factual confirmations" }).textContent)
    .toContain("Python backend developer building APIs.")
  fireEvent.click(screen.getByRole("button", { name: "Confirm these 1 selected factual rewrite" }))
  expect(screen.getByText("Pending factual confirmations: 0")).toBeTruthy()
  const sourceEquivalent = screen.getByLabelText("Generated Professional Summary proposal 2")
  expect(sourceEquivalent.value).toBe("Python APIs.")
  fireEvent.click(screen.getByLabelText("Include Professional Summary proposal 1"))
  expect(screen.getByText("Pending factual confirmations: 0")).toBeTruthy()
  const apply = screen.getByRole("button", { name: "Apply reviewed changes" })
  expect(apply.disabled).toBe(false)
  fireEvent.click(apply)
  await waitFor(() => expect(onApply).toHaveBeenCalledWith(
    [{ heading: "Professional Summary", items: [expect.objectContaining({ text: "Python APIs." })] }],
    "",
    proposal.header,
  ))
})

it("does not let an excluded unconfirmed proposal block valid selected content", async () => {
  const onApply = vi.fn()
  await generate({
    ...proposal,
    sections: [{
      heading: "Professional Summary",
      items: [
        semanticItem,
        { text: "Python APIs.", original: "Python APIs.", evidence: [], requires_confirmation: false },
      ],
    }],
  }, onApply)
  expect(screen.getByText("Pending factual confirmations: 1")).toBeTruthy()
  fireEvent.click(screen.getByLabelText("Include Professional Summary proposal 1"))
  expect(screen.getByText("Pending factual confirmations: 0")).toBeTruthy()
  expect(screen.getByRole("button", { name: "Apply reviewed changes" }).disabled).toBe(false)
  fireEvent.click(screen.getByRole("button", { name: "Apply reviewed changes" }))
  await waitFor(() => expect(onApply).toHaveBeenCalledWith(
    [{ heading: "Professional Summary", items: [expect.objectContaining({ text: "Python APIs." })] }],
    "",
    proposal.header,
  ))
})

it("does not require confirmation for unchanged or formatting-only source-equivalent text", async () => {
  await generate({
    ...proposal,
    sections: [{
      heading: "Skills",
      items: [{
        text: "Python, FastAPI.",
        original: "Python, FastAPI.",
        evidence: [],
        requires_confirmation: false,
      }],
    }],
  })
  const apply = screen.getByRole("button", { name: "Apply reviewed changes" })
  expect(apply.disabled).toBe(false)
  fireEvent.change(screen.getByLabelText("Generated Skills proposal 1"), {
    target: { value: "  python  FastAPI  " },
  })
  expect(apply.disabled).toBe(false)
  expect(screen.queryByLabelText(/I confirm every claim/)).toBeNull()
})

it("invalidates confirmation when a semantic claim is edited and permits restoring its original", async () => {
  const onApply = await generate()
  fireEvent.click(screen.getByLabelText(/I confirm every claim/))
  const apply = screen.getByRole("button", { name: "Apply reviewed changes" })
  expect(apply.disabled).toBe(false)
  fireEvent.change(screen.getByLabelText("Generated Professional Summary proposal 1"), {
    target: { value: "Python backend developer leading a team." },
  })
  expect(screen.getByText("Pending factual confirmations: 1")).toBeTruthy()
  expect(apply.disabled).toBe(true)
  fireEvent.change(screen.getByLabelText("Generated Professional Summary proposal 1"), {
    target: { value: semanticItem.original },
  })
  expect(screen.getByText("Pending factual confirmations: 0")).toBeTruthy()
  expect(apply.disabled).toBe(false)
  expect(onApply).not.toHaveBeenCalled()
})

it("keeps the proposal and displays an actionable error when applying fails", async () => {
  const onApply = vi.fn().mockRejectedValue(new Error("Server evidence check rejected this claim."))
  await generate(proposal, onApply)
  fireEvent.click(screen.getByLabelText(/I confirm every claim/))
  fireEvent.click(screen.getByRole("button", { name: "Apply reviewed changes" }))
  expect((await screen.findByRole("alert")).textContent).toContain("Server evidence check rejected this claim.")
  expect(screen.getByLabelText("Generated Professional Summary proposal 1")).toBeTruthy()
  expect(screen.getByRole("button", { name: "Apply reviewed changes" }).disabled).toBe(false)
})

it("rejects generated content without changing the editor", async () => {
  const onApply = await generate()
  fireEvent.click(screen.getByRole("button", { name: "Reject generated content" }))
  expect(onApply).not.toHaveBeenCalled()
})

it("preserves the draft when generation fails", async () => {
  generateOptimizedResume.mockRejectedValue(new Error("Provider unavailable"))
  const onApply = vi.fn()
  render(<ResumeGenerator context={context} sections={[]} onApply={onApply} />)
  fireEvent.click(screen.getByRole("button", { name: "Generate AI-Optimized Resume" }))
  expect((await screen.findByRole("alert")).textContent).toContain("Provider unavailable")
  expect(onApply).not.toHaveBeenCalled()
})

it("blocks a proposal after its source context changes", async () => {
  generateOptimizedResume.mockResolvedValue(proposal)
  const onApply = vi.fn()
  const { rerender } = render(<ResumeGenerator context={context} sections={[]} onApply={onApply} />)
  fireEvent.click(screen.getByRole("button", { name: "Generate AI-Optimized Resume" }))
  await screen.findByText("Pending factual confirmations: 1")
  rerender(<ResumeGenerator context={{ ...context, jobDescription: "A newer target role with Python." }} sections={[]} onApply={onApply} />)
  expect(screen.getByRole("status").textContent).toContain("Generate again")
  expect(screen.queryByRole("button", { name: "Apply reviewed changes" })).toBeNull()
  expect(onApply).not.toHaveBeenCalled()
})
