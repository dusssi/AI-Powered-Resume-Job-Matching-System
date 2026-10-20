import { describe, expect, it } from "vitest"
import {
  EXPERIENCE_LEVEL_OPTIONS,
  SHORTLIST_STATUS_OPTIONS,
  SHORTLIST_NOTE_MAX,
  candidateLocation,
  employmentTypeLabel,
  experienceLevelLabel,
  formatDate,
  formatDateRange,
  formatExperienceYears,
  formatPercent,
  parseSkillsInput,
  percentValue,
  safeExternalUrl,
  shortlistStatusLabel,
  shortlistStatusTone,
  workModeLabel,
} from "./recruiter"

describe("recruiter presentation helpers", () => {
  it("parses comma/newline skills, trims and de-duplicates case-insensitively", () => {
    expect(parseSkillsInput(" Python, FastAPI\nPython ,  , Docker\nfastapi ")).toEqual([
      "Python", "FastAPI", "Docker",
    ])
    expect(parseSkillsInput("")).toEqual([])
    expect(parseSkillsInput(null)).toEqual([])
    expect(parseSkillsInput("Node.js, CI/CD")).toEqual(["Node.js", "CI/CD"])
  })

  it("formats server ratios for display without combining components", () => {
    expect(formatPercent(0.736)).toBe("74%")
    expect(formatPercent(1)).toBe("100%")
    expect(formatPercent(0)).toBe("0%")
    // Values outside 0..1 are clamped for display only.
    expect(formatPercent(1.4)).toBe("100%")
    expect(formatPercent(-0.2)).toBe("0%")
    expect(formatPercent(null)).toBe("Not available")
    expect(formatPercent("abc")).toBe("Not available")
    expect(percentValue(0.5)).toBe(50)
    expect(percentValue(undefined)).toBe(null)
  })

  it("labels shortlist states and experience/work/employment options", () => {
    expect(shortlistStatusLabel("new")).toBe("New")
    expect(shortlistStatusLabel("reviewed")).toBe("Reviewed")
    expect(shortlistStatusLabel("shortlisted")).toBe("Shortlisted")
    expect(shortlistStatusLabel("rejected")).toBe("Rejected")
    expect(shortlistStatusLabel(null)).toBe("Not reviewed")
    expect(shortlistStatusTone("shortlisted")).toBe("success")
    expect(shortlistStatusTone("unknown")).toBe("neutral")
    expect(SHORTLIST_STATUS_OPTIONS.map((option) => option.value)).toEqual([
      "new", "reviewed", "shortlisted", "rejected",
    ])
    expect(SHORTLIST_NOTE_MAX).toBe(2000)

    expect(experienceLevelLabel("mid")).toBe("Mid level")
    expect(experienceLevelLabel("contractor")).toBe("contractor")
    expect(EXPERIENCE_LEVEL_OPTIONS[0]).toEqual({ value: "student", label: "Student" })
    expect(workModeLabel("remote")).toBe("Remote")
    expect(employmentTypeLabel("full_time")).toBe("Full-time")
  })

  it("formats dates and ranges, including current roles", () => {
    expect(formatDate("2026-10-20T12:00:00Z")).toMatch(/2026/)
    expect(formatDate("not-a-date")).toBe("")
    expect(formatDateRange("2023-01-01", null, true)).toMatch(/^Jan 2023 – Present$/)
    expect(formatDateRange("2023-01-01", "2024-06-01")).toMatch(/^Jan 2023 – Jun 2024$/)
    expect(formatDateRange(null, null, false)).toBe("")
    expect(formatExperienceYears(3.5)).toBe("3.5 years")
    expect(formatExperienceYears(1)).toBe("1 year")
    expect(formatExperienceYears(null)).toBe("")
  })

  it("builds location labels only from provided parts", () => {
    expect(candidateLocation({
      current_city: "Pune", current_state: "Maharashtra", current_country: "India",
    })).toBe("Pune, Maharashtra, India")
    expect(candidateLocation({ current_city: null, current_state: " ", current_country: "India" }))
      .toBe("India")
    expect(candidateLocation({})).toBe("")
  })

  it("allows only http(s) profile links", () => {
    expect(safeExternalUrl("https://example.test/profile")).toBe(
      "https://example.test/profile",
    )
    expect(safeExternalUrl("http://example.test")).toBe("http://example.test/")
    expect(safeExternalUrl("javascript:alert(1)")).toBe(null)
    expect(safeExternalUrl("data:text/html,hi")).toBe(null)
    expect(safeExternalUrl("not a url")).toBe(null)
    expect(safeExternalUrl("")).toBe(null)
  })
})
