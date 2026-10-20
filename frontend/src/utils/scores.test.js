import { describe, expect, it } from "vitest"
import { formatScore, scoreBarWidth } from "./scores"

describe("matching score presentation", () => {
  it("preserves signed cosine similarity in the displayed percentage", () => {
    expect(formatScore(-0.24)).toBe("-24%")
    expect(formatScore(0.78)).toBe("78%")
  })

  it("does not invent a value when the API score is absent or invalid", () => {
    expect(formatScore(null)).toBe("Unavailable")
    expect(formatScore(Number.NaN)).toBe("Unavailable")
  })

  it("bounds only the decorative bar to its visual track", () => {
    expect(scoreBarWidth(-0.24)).toBe("0%")
    expect(scoreBarWidth(0.72)).toBe("72%")
    expect(scoreBarWidth(1.2)).toBe("100%")
  })
})
