import { describe, expect, it } from "vitest"
import { safeExternalUrl } from "./externalLinks"

describe("safeExternalUrl", () => {
  it("accepts provider HTTP and HTTPS links", () => {
    expect(safeExternalUrl("https://jobs.example.test/role")).toBe("https://jobs.example.test/role")
    expect(safeExternalUrl("http://jobs.example.test/role")).toBe("http://jobs.example.test/role")
  })

  it("rejects absent, malformed, and non-web protocols", () => {
    expect(safeExternalUrl(undefined)).toBeNull()
    expect(safeExternalUrl("not a URL")).toBeNull()
    expect(safeExternalUrl("javascript:alert(1)")).toBeNull()
  })
})
