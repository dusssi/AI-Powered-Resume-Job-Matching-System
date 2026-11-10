import { fireEvent, render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"
import ParsedFieldReview from "./ParsedFieldReview"

describe("ParsedFieldReview", () => {
  it("groups facts and exposes source review actions", () => {
    const onReviewFact = vi.fn()
    const onCorrectionChange = vi.fn()
    const fact = { id: 4, category: "skill", extracted_value: "Python", effective_value: "Python", review_status: "unreviewed", extraction_status: "detected", evidence_excerpt: "Built Python APIs", page_number: 1 }
    render(<ParsedFieldReview facts={[fact]} onReviewFact={onReviewFact} onCorrectionChange={onCorrectionChange} />)
    expect(screen.getByRole("heading", { name: "Skills and technologies" })).toBeInTheDocument()
    expect(screen.getByText("Built Python APIs")).toBeInTheDocument()
    fireEvent.click(screen.getByRole("button", { name: "Confirm" }))
    expect(onReviewFact).toHaveBeenCalledWith(fact, "confirm")
  })
  it("shows an honest empty state", () => {
    render(<ParsedFieldReview facts={[]} />)
    expect(screen.getByText(/No facts could be extracted/)).toBeInTheDocument()
  })
})
