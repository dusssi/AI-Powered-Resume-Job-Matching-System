import { authFetch } from "./authFetch"
/**
 * Recruiter API client.
 *
 * Mirrors the existing `/recruiter` FastAPI router exactly: job postings
 * owned by the signed-in recruiter, job-agnostic candidate discovery,
 * job-scoped ranked candidates and detail (so blind hiring applies), and
 * the shortlist workflow. No endpoint, field or score is invented here.
 *
 * The backend remains the authority for role checks, ownership, blind
 * masking and the 70% semantic / 30% skill hybrid score. This module only
 * validates local identifiers, sends the documented payloads and turns
 * failures into typed, readable errors.
 *
 * @typedef {Object} JobPosting
 * @property {number} id
 * @property {number} recruiter_id
 * @property {string} title
 * @property {string} description
 * @property {string[]} required_skills
 * @property {string|null} company
 * @property {string|null} location
 * @property {string|null} work_mode
 * @property {string|null} employment_type
 * @property {boolean} is_blind
 * @property {boolean} is_active
 * @property {string} created_at
 * @property {string} updated_at
 *
 * @typedef {Object} JobPostingInput
 * @property {string} title
 * @property {string} description
 * @property {string[]} [required_skills]
 * @property {string|null} [company]
 * @property {string|null} [location]
 * @property {string|null} [work_mode]
 * @property {string|null} [employment_type]
 * @property {boolean} [is_blind]
 * @property {boolean} [is_active]
 *
 * @typedef {Object} CandidateSummary
 * @property {number} user_id
 * @property {string} name
 * @property {string|null} headline
 * @property {string|null} current_city
 * @property {string|null} current_state
 * @property {string|null} current_country
 * @property {string|null} experience_level
 * @property {number|null} total_experience_years
 * @property {string[]} skills
 * @property {number} resume_count
 * @property {number|null} latest_resume_id
 *
 * @typedef {Object} CandidateSearchFilters
 * @property {string} [q]
 * @property {string} [skill]
 * @property {string} [location]
 * @property {string} [experience_level]
 * @property {string} [domain]
 *
 * @typedef {"new"|"reviewed"|"shortlisted"|"rejected"} ShortlistStatus
 *
 * @typedef {Object} RankedCandidate
 * @property {number} user_id
 * @property {string} name
 * @property {string|null} headline
 * @property {number} match_score Server-computed weighted hybrid score; semantic cosine can make this signed.
 * @property {number} semantic_score Server-computed cosine similarity (normally -1..1 for normalized embeddings).
 * @property {number} skill_match Server-computed skill compatibility proportion (0..1).
 * @property {string[]} matched_skills
 * @property {string[]} missing_skills
 * @property {string} explanation
 * @property {string[]} skills
 * @property {string|null} experience_level
 * @property {number|null} total_experience_years
 * @property {string|null} current_location
 * @property {number|null} resume_id
 * @property {ShortlistStatus|null} shortlist_status
 *
 * @typedef {Object} RankedCandidatesResponse
 * @property {number} job_id
 * @property {string} job_title
 * @property {boolean} is_blind
 * @property {number} candidate_count
 * @property {RankedCandidate[]} candidates
 *
 * @typedef {Object} CandidateDetail
 * @property {number} user_id
 * @property {string} name
 * @property {string|null} headline
 * @property {string|null} professional_summary
 * @property {string|null} current_city
 * @property {string|null} current_state
 * @property {string|null} current_country
 * @property {string|null} phone
 * @property {string|null} linkedin_url
 * @property {string|null} portfolio_url
 * @property {string|null} github_url
 * @property {string|null} experience_level
 * @property {number|null} total_experience_years
 * @property {string[]} skills
 * @property {Array<Record<string, unknown>>} education
 * @property {Array<Record<string, unknown>>} experience
 * @property {Array<Record<string, unknown>>} projects
 * @property {Array<Record<string, unknown>>} certifications
 * @property {Array<Record<string, unknown>>} resumes
 *
 * @typedef {Object} ShortlistEntry
 * @property {number} id
 * @property {number} job_posting_id
 * @property {number} candidate_user_id
 * @property {string} candidate_name
 * @property {ShortlistStatus} status
 * @property {string|null} note
 * @property {string} created_at
 * @property {string} updated_at
 */

import { notifySessionExpired } from "./authService"
import { apiUrl } from "./apiConfig"
import { SHORTLIST_NOTE_MAX } from "../utils/recruiter"

export const SHORTLIST_STATUS_VALUES = Object.freeze([
  "new",
  "reviewed",
  "shortlisted",
  "rejected",
])

export class RecruiterApiError extends Error {
  constructor(status, message, issues = []) {
    super(message)
    this.name = "RecruiterApiError"
    this.status = status
    this.issues = issues
  }
}

function responseMessage(status, data) {
  if (status === 401) {
    return "Your session has expired. Please sign in again."
  }

  if (Array.isArray(data?.detail)) {
    const issues = data.detail
      .slice(0, 3)
      .map(({ loc, msg }) => {
        const field = Array.isArray(loc)
          ? loc.filter((part) => part !== "body").join(".")
          : ""
        return field ? `${field}: ${msg}` : msg
      })
      .filter(Boolean)

    return issues.join(" ") || "Please check the highlighted fields."
  }

  return typeof data?.detail === "string"
    ? data.detail
    : `The request failed (${status}). Please try again.`
}

function positiveId(value, label) {
  const id = Number(value)

  if (!Number.isSafeInteger(id) || id < 1) {
    throw new Error(`${label} must be a positive integer.`)
  }

  return id
}

function jobId(value) {
  return positiveId(value, "A valid job ID")
}

function candidateId(value) {
  return positiveId(value, "A valid candidate ID")
}

function jobPath(value) {
  return `/recruiter/jobs/${jobId(value)}`
}

function shortlistPath(job, candidate) {
  return `${jobPath(job)}/shortlist/${candidateId(candidate)}`
}

async function request(path, { method = "GET", body, signal } = {}) {
  const token = localStorage.getItem("access_token")

  if (!token) {
    throw new RecruiterApiError(
      401,
      "Please sign in to access the recruiter workspace.",
    )
  }

  const headers = { Authorization: `Bearer ${token}` }
  if (body !== undefined) headers["Content-Type"] = "application/json"

  let response

  try {
    response = await authFetch(apiUrl(path), {
      method,
      headers,
      ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
      ...(signal ? { signal } : {}),
    })
  } catch (error) {
    if (error?.name === "AbortError") throw error
    throw new RecruiterApiError(
      0,
      "Unable to reach the server. Check your connection and try again.",
    )
  }

  if (response.status === 204) return null

  let data

  try {
    const text = await response.text()
    data = text ? JSON.parse(text) : null
  } catch {
    throw new RecruiterApiError(
      response.status,
      "The server returned an unreadable response. Please try again.",
    )
  }

  if (!response.ok) {
    if (response.status === 401) {
      notifySessionExpired()
    }

    throw new RecruiterApiError(
      response.status,
      responseMessage(response.status, data),
      Array.isArray(data?.detail) ? data.detail : [],
    )
  }

  return data
}

// ---------------------------------------------------------------------
// Job postings (recruiter-owned)
// ---------------------------------------------------------------------

/** @returns {Promise<JobPosting[]>} */
export const listJobPostings = ({ signal } = {}) =>
  request("/recruiter/jobs", { signal })

/**
 * @param {JobPostingInput} body
 * @returns {Promise<JobPosting>}
 */
export const createJobPosting = (body) =>
  request("/recruiter/jobs", { method: "POST", body })

/**
 * @param {number} id
 * @returns {Promise<JobPosting>}
 */
export const getJobPosting = (id, { signal } = {}) =>
  request(jobPath(id), { signal })

/**
 * Partial update: only the supplied fields change.
 *
 * @param {number} id
 * @param {Partial<JobPostingInput>} patch
 * @returns {Promise<JobPosting>}
 */
export const updateJobPosting = (id, patch) =>
  request(jobPath(id), { method: "PATCH", body: patch })

/**
 * @param {number} id
 * @returns {Promise<null>}
 */
export const deleteJobPosting = (id) =>
  request(jobPath(id), { method: "DELETE" })

// ---------------------------------------------------------------------
// Candidate discovery (directory is not job-scoped by contract)
// ---------------------------------------------------------------------

/**
 * Search/filter the candidate directory. Blank filters are omitted, so
 * `{}` lists every candidate.
 *
 * Passing `jobId` scopes the response to an owned posting so the backend
 * applies that posting's blind-hiring mask. Without it the directory is
 * the platform-wide, non-masked listing.
 *
 * @param {CandidateSearchFilters} [filters]
 * @param {{signal?: AbortSignal, jobId?: number|string}} [options]
 * @returns {Promise<CandidateSummary[]>}
 */
export function searchCandidates(filters = {}, { signal, jobId } = {}) {
  const params = []

  if (jobId !== undefined && jobId !== null && jobId !== "") {
    params.push(`job_id=${positiveId(jobId, "A valid job ID")}`)
  }

  for (const key of ["q", "skill", "location", "experience_level", "domain"]) {
    const value = filters?.[key]

    if (typeof value === "string" && value.trim()) {
      params.push(`${key}=${encodeURIComponent(value.trim())}`)
    }
  }

  const query = params.length ? `?${params.join("&")}` : ""

  return request(`/recruiter/candidates${query}`, { signal })
}

// ---------------------------------------------------------------------
// Ranked candidates and job-scoped detail
// ---------------------------------------------------------------------

/**
 * Ranked candidates for one owned posting. The server order and scores
 * are authoritative; the UI must not re-rank or recompute them.
 *
 * @param {number} id
 * @returns {Promise<RankedCandidatesResponse>}
 */
export const getRankedCandidates = (id, { signal } = {}) =>
  request(`${jobPath(id)}/candidates`, { signal })

/**
 * Candidate detail is job-scoped on purpose: `job_id` is required so the
 * backend can apply that posting's blind-hiring flag.
 *
 * @param {number} id Candidate user ID.
 * @param {number} job Job posting ID.
 * @returns {Promise<CandidateDetail>}
 */
export const getCandidateDetail = (id, job, { signal } = {}) =>
  request(
    `/recruiter/candidates/${candidateId(id)}?job_id=${jobId(job)}`,
    { signal },
  )

// ---------------------------------------------------------------------
// Shortlist workflow
// ---------------------------------------------------------------------

/**
 * @param {number} job
 * @returns {Promise<ShortlistEntry[]>}
 */
export const listShortlist = (job, { signal } = {}) =>
  request(`${jobPath(job)}/shortlist`, { signal })

/**
 * Create or replace one shortlist entry (status + note). This is the
 * backend's documented upsert, so a status-only change still sends the
 * note value the caller wants persisted.
 *
 * @param {number} job
 * @param {number} candidate
 * @param {{status: ShortlistStatus, note?: string|null}} entry
 * @returns {Promise<ShortlistEntry>}
 */
export function saveShortlistEntry(job, candidate, entry) {
  if (!entry || typeof entry !== "object") {
    throw new Error("A review status is required.")
  }

  if (!SHORTLIST_STATUS_VALUES.includes(entry.status)) {
    throw new Error("Choose a valid review status.")
  }

  const note = entry.note ?? null

  if (note !== null && typeof note !== "string") {
    throw new Error("A review note must be text.")
  }

  if (typeof note === "string" && note.length > SHORTLIST_NOTE_MAX) {
    throw new Error(
      `A review note cannot be longer than ${SHORTLIST_NOTE_MAX} characters.`,
    )
  }

  return request(shortlistPath(job, candidate), {
    method: "POST",
    body: { status: entry.status, note },
  })
}

/**
 * @param {number} job
 * @param {number} candidate
 * @returns {Promise<null>}
 */
export const removeShortlistEntry = (job, candidate) =>
  request(shortlistPath(job, candidate), { method: "DELETE" })
