import { describe, expect, it } from "vitest"
import {
  describeJobDescriptionSource,
  parseJobDescription,
} from "./jobDescription"

describe("parseJobDescription", () => {
  it("keeps every paragraph and never drops text", () => {
    const blocks = parseJobDescription(
      "We are hiring a backend engineer.\n\nOwn the settlement platform.",
    )

    expect(blocks).toEqual([
      { type: "paragraph", text: "We are hiring a backend engineer." },
      { type: "paragraph", text: "Own the settlement platform." },
    ])
  })

  it("recognises bullet markers from plain text and HTML-derived lists", () => {
    const blocks = parseJobDescription(
      "- Design APIs\n* Tune PostgreSQL\n\u2022 Run on-call\n1. Own migrations",
    )

    expect(blocks.every((block) => block.type === "bullet")).toBe(true)
    expect(blocks.map((block) => block.text)).toEqual([
      "Design APIs",
      "Tune PostgreSQL",
      "Run on-call",
      "Own migrations",
    ])
  })

  it("tolerates empty and non-string input", () => {
    expect(parseJobDescription("")).toEqual([])
    expect(parseJobDescription(undefined)).toEqual([])
    expect(parseJobDescription(null)).toEqual([])
  })
})

describe("describeJobDescriptionSource", () => {
  it("says when the advert is complete", () => {
    expect(
      describeJobDescriptionSource({
        description_complete: true,
        fallback_reason: null,
      }),
    ).toMatch(/Full advert retrieved/)
  })

  it("states the provider limitation instead of implying completeness", () => {
    expect(
      describeJobDescriptionSource({
        description_complete: false,
        fallback_reason: "provider_details_not_supported",
      }),
    ).toMatch(/shortened excerpt/)

    expect(
      describeJobDescriptionSource({
        description_complete: false,
        fallback_reason: "provider_details_failed",
      }),
    ).toMatch(/could not be reached/)
  })

  it("returns nothing when there is no payload", () => {
    expect(describeJobDescriptionSource(null)).toBe("")
  })
})
