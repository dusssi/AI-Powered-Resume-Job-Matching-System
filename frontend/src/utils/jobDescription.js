/**
 * Turn provider advert text into renderable blocks.
 *
 * Adzuna returns plain text (sometimes with HTML-derived line breaks), so a
 * paragraph/bullet split is enough. Nothing is dropped: every non-empty line
 * becomes exactly one block, which keeps long adverts fully readable.
 */
const BULLET_PREFIX = /^(?:[-*\u2022\u00b7]|\d+[.)])\s+/

export function parseJobDescription(value) {
  const text = typeof value === "string" ? value : ""

  return text
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => {
      if (BULLET_PREFIX.test(line)) {
        return { type: "bullet", text: line.replace(BULLET_PREFIX, "") }
      }
      return { type: "paragraph", text: line }
    })
}

/**
 * Human-readable provenance label for an advert payload, so the UI never
 * presents a provider excerpt as a complete description.
 */
export function describeJobDescriptionSource(details) {
  if (!details) return ""
  if (details.description_complete) {
    return "Full advert retrieved from the job provider."
  }
  switch (details.fallback_reason) {
    case "provider_details_not_supported":
      return "The job board publishes only a shortened excerpt of this advert through its API. Open the original listing for the complete posting."
    case "provider_details_unavailable":
      return "The provider did not return this advert. This is the excerpt saved with your match."
    case "provider_details_failed":
      return "The provider could not be reached. This is the excerpt saved with your match."
    default:
      return "This is the excerpt saved with your match."
  }
}
