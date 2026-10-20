// Matching scores are fractions in API payloads. Semantic cosine similarity
// can be negative; skill compatibility is a [0, 1] proportion. Keep the
// displayed value signed and only clamp the decorative bar to its track.
export function formatScore(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) return "Unavailable"
  return `${Math.round(value * 100)}%`
}

export function scoreBarWidth(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) return "0%"
  return `${Math.max(0, Math.min(100, value * 100))}%`
}
