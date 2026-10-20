/**
 * Presentation helpers and option lists for the recruiter surface.
 *
 * These values mirror the backend contract (profile enums and the
 * recruiter schema). Nothing here ranks, scores or invents candidates:
 * match scores and their explanation always come from the API, and the
 * helpers below only format or label what the server returned.
 */

export const MAX_JOB_SKILLS = 50
export const MAX_TITLE_LENGTH = 200
// Mirrors ShortlistIn.note's max_length in the backend schema.
export const SHORTLIST_NOTE_MAX = 2000

export const SHORTLIST_STATUS_OPTIONS = Object.freeze([
  { value: "new", label: "New", tone: "neutral" },
  { value: "reviewed", label: "Reviewed", tone: "info" },
  { value: "shortlisted", label: "Shortlisted", tone: "success" },
  { value: "rejected", label: "Rejected", tone: "danger" },
])

export const EXPERIENCE_LEVEL_OPTIONS = Object.freeze([
  { value: "student", label: "Student" },
  { value: "entry", label: "Entry level" },
  { value: "junior", label: "Junior" },
  { value: "mid", label: "Mid level" },
  { value: "senior", label: "Senior" },
  { value: "lead", label: "Lead" },
  { value: "executive", label: "Executive" },
])

export const WORK_MODE_OPTIONS = Object.freeze([
  { value: "onsite", label: "On-site" },
  { value: "hybrid", label: "Hybrid" },
  { value: "remote", label: "Remote" },
])

export const EMPLOYMENT_TYPE_OPTIONS = Object.freeze([
  { value: "full_time", label: "Full-time" },
  { value: "part_time", label: "Part-time" },
  { value: "internship", label: "Internship" },
  { value: "contract", label: "Contract" },
  { value: "freelance", label: "Freelance" },
  { value: "volunteer", label: "Volunteer" },
])

export const DOMAIN_OPTIONS = Object.freeze([
  { value: "technology", label: "Technology" },
  { value: "finance", label: "Finance" },
  { value: "sales", label: "Sales" },
  { value: "marketing", label: "Marketing" },
  { value: "hr", label: "Human resources" },
  { value: "operations", label: "Operations" },
  { value: "education", label: "Education" },
  { value: "healthcare", label: "Healthcare" },
  { value: "design", label: "Design" },
  { value: "customer_support", label: "Customer support" },
  { value: "other", label: "Other" },
])

// The lock is implemented by the backend (SEMANTIC_WEIGHT / SKILL_WEIGHT).
// This sentence is explanatory copy, never a client-side calculation.
export const SCORING_NOTE =
  "Match score = 70% semantic similarity + 30% skill compatibility, computed by the backend. It is decision support for human review, not a hiring recommendation."

const STATUS_BY_VALUE = Object.fromEntries(
  SHORTLIST_STATUS_OPTIONS.map((option) => [option.value, option]),
)

export function shortlistStatusLabel(value) {
  return STATUS_BY_VALUE[value]?.label ?? "Not reviewed"
}

export function shortlistStatusTone(value) {
  return STATUS_BY_VALUE[value]?.tone ?? "neutral"
}

export function optionLabel(options, value) {
  if (!value) return ""
  return options.find((option) => option.value === value)?.label ?? String(value)
}

export function experienceLevelLabel(value) {
  return value ? optionLabel(EXPERIENCE_LEVEL_OPTIONS, value) : ""
}

export function workModeLabel(value) {
  return value ? optionLabel(WORK_MODE_OPTIONS, value) : ""
}

export function employmentTypeLabel(value) {
  return value ? optionLabel(EMPLOYMENT_TYPE_OPTIONS, value) : ""
}

function parseDate(value) {
  if (typeof value !== "string" || !value.trim()) return null

  // A plain date is interpreted in local time so the displayed day
  // never shifts backwards because of a UTC offset.
  const normalized = /^\d{4}-\d{2}-\d{2}$/.test(value)
    ? `${value}T00:00:00`
    : value
  const date = new Date(normalized)

  return Number.isNaN(date.getTime()) ? null : date
}

export function formatDate(value) {
  const date = parseDate(value)
  if (!date) return ""

  return date.toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  })
}

export function formatMonth(value) {
  const date = parseDate(value)
  if (!date) return ""

  return date.toLocaleDateString(undefined, {
    month: "short",
    year: "numeric",
  })
}

export function formatDateRange(start, end, isCurrent = false) {
  const from = formatMonth(start)
  const to = isCurrent ? "Present" : formatMonth(end)

  if (from && to) return `${from} – ${to}`
  return from || to
}

function joinLocation(parts) {
  const cleaned = parts
    .filter((part) => typeof part === "string" && part.trim())
    .map((part) => part.trim())

  return cleaned.length ? cleaned.join(", ") : ""
}

export function candidateLocation(candidate) {
  return joinLocation([
    candidate?.current_city,
    candidate?.current_state,
    candidate?.current_country,
  ])
}

export function jobLocation(job) {
  return joinLocation([job?.location])
}

/**
 * Show a server-provided ratio as a whole percentage.
 *
 * This is display-only; it never combines components or changes their
 * weights. Missing or non-numeric values are shown as "Not available".
 */
export function percentValue(value) {
  const number = Number(value)

  if (value === null || value === undefined || !Number.isFinite(number)) {
    return null
  }

  return Math.round(Math.max(0, Math.min(1, number)) * 100)
}

export function formatPercent(value) {
  const percent = percentValue(value)
  return percent === null ? "Not available" : `${percent}%`
}

export function formatExperienceYears(value) {
  const number = Number(value)

  if (value === null || value === undefined || !Number.isFinite(number)) {
    return ""
  }

  return `${number} ${number === 1 ? "year" : "years"}`
}

/** Parse the comma/newline separated skills field into a clean list. */
export function parseSkillsInput(value) {
  const seen = new Set()
  const skills = []

  for (const part of String(value ?? "").split(/[,\n]/)) {
    const skill = part.trim().replace(/\s+/g, " ")

    if (!skill) continue

    const key = skill.toLowerCase()
    if (seen.has(key)) continue

    seen.add(key)
    skills.push(skill)
  }

  return skills
}

/**
 * Only http(s) links may become anchors. Profile URLs are validated by
 * the backend, but rejecting other schemes here is cheap defence in
 * depth against values already stored by older clients.
 */
export function safeExternalUrl(value) {
  if (typeof value !== "string" || !value.trim()) return null

  try {
    const url = new URL(value.trim())
    return url.protocol === "http:" || url.protocol === "https:"
      ? url.href
      : null
  } catch {
    return null
  }
}
