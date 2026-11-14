import { beforeEach, describe, expect, it, vi } from "vitest"
import {
  RecruiterApiError,
  SHORTLIST_STATUS_VALUES,
  createJobPosting,
  deleteJobPosting,
  getCandidateDetail,
  getJobPosting,
  getRankedCandidates,
  listJobPostings,
  listShortlist,
  removeShortlistEntry,
  saveShortlistEntry,
  searchCandidates,
  updateJobPosting,
} from "./recruiterService"
import { SESSION_EXPIRED_EVENT } from "./authService"

function reply(body, status = 200) {
  return {
    status,
    ok: status >= 200 && status < 300,
    text: vi.fn().mockResolvedValue(
      body === undefined ? "" : typeof body === "string" ? body : JSON.stringify(body),
    ),
  }
}

let fetchMock

beforeEach(() => {
  localStorage.setItem("access_token", "test-jwt")
  fetchMock = vi.fn().mockResolvedValue(reply({}))
  vi.stubGlobal("fetch", fetchMock)
})

describe("recruiter API client", () => {
  it("uses the documented job-posting endpoints with auth and JSON bodies", async () => {
    fetchMock
      .mockResolvedValueOnce(reply([]))
      .mockResolvedValueOnce(reply({ id: 4 }))
      .mockResolvedValueOnce(reply({ id: 4 }))
      .mockResolvedValueOnce(reply({ id: 4 }))
      .mockResolvedValueOnce(reply(undefined, 204))

    const input = {
      title: "Backend Engineer",
      description: "Build APIs.",
      required_skills: ["Python"],
      company: null,
      location: "Pune",
      work_mode: "hybrid",
      employment_type: "full_time",
      is_blind: true,
      is_active: true,
    }

    await listJobPostings()
    await createJobPosting(input)
    await getJobPosting(4)
    await updateJobPosting(4, { title: "Senior Backend Engineer" })
    await deleteJobPosting(4)

    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
      "/api/recruiter/jobs",
      "/api/recruiter/jobs",
      "/api/recruiter/jobs/4",
      "/api/recruiter/jobs/4",
      "/api/recruiter/jobs/4",
    ])
    expect(fetchMock.mock.calls.map(([, options]) => options.method)).toEqual([
      "GET", "POST", "GET", "PATCH", "DELETE",
    ])
    expect(fetchMock.mock.calls[0][1].headers).toEqual({
      Authorization: "Bearer test-jwt",
    })
    expect(fetchMock.mock.calls[1][1].headers).toEqual({
      Authorization: "Bearer test-jwt",
      "Content-Type": "application/json",
    })
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual(input)
    expect(JSON.parse(fetchMock.mock.calls[3][1].body)).toEqual({
      title: "Senior Backend Engineer",
    })
    expect(fetchMock.mock.calls[4][1]).not.toHaveProperty("body")
  })

  it("returns null for the shortlist/job 204 responses", async () => {
    fetchMock
      .mockResolvedValueOnce(reply(undefined, 204))
      .mockResolvedValueOnce(reply(undefined, 204))

    await expect(deleteJobPosting(2)).resolves.toBe(null)
    await expect(removeShortlistEntry(2, 9)).resolves.toBe(null)
  })

  it("requires a job context and encodes supported search filters", async () => {
    fetchMock.mockResolvedValue(reply([]))

    await searchCandidates({
      q: "a b & c",
      skill: "  Python  ",
      ignored: "value",
    }, { jobId: 5 })
    await searchCandidates({ skill: "SQL" }, { jobId: 7 })
    await searchCandidates({}, { jobId: "8" })

    expect(fetchMock.mock.calls[0][0]).toBe(
      "/api/recruiter/candidates?job_id=5&q=a%20b%20%26%20c&skill=Python",
    )
    expect(fetchMock.mock.calls[1][0]).toBe(
      "/api/recruiter/candidates?job_id=7&skill=SQL",
    )
    expect(fetchMock.mock.calls[2][0]).toBe("/api/recruiter/candidates?job_id=8")
    expect(() => searchCandidates()).toThrow("A valid job ID")
    expect(() => searchCandidates({}, { jobId: 0 })).toThrow("A valid job ID")
  })

  it("uses the job-scoped ranking and candidate-detail paths", async () => {
    fetchMock.mockResolvedValue(reply({}))

    await getRankedCandidates(7)
    await getCandidateDetail(3, 7)
    await getCandidateDetail("7b0e4546-8a09-4e56-976e-7dc5f2e6480d", 7)

    expect(fetchMock.mock.calls[0][0]).toBe("/api/recruiter/jobs/7/candidates")
    expect(fetchMock.mock.calls[1][0]).toBe(
      "/api/recruiter/candidates/3?job_id=7",
    )
    expect(fetchMock.mock.calls[2][0]).toBe(
      "/api/recruiter/candidates/7b0e4546-8a09-4e56-976e-7dc5f2e6480d?job_id=7",
    )
  })

  it("lists and upserts shortlist review status plus notes", async () => {
    const saved = {
      id: 11,
      job_posting_id: 7,
      candidate_user_id: 3,
      candidate_name: "Hidden candidate",
      status: "shortlisted",
      note: "Strong evidence.",
      created_at: "2026-10-20T00:00:00Z",
      updated_at: "2026-10-20T00:00:00Z",
    }
    fetchMock
      .mockResolvedValueOnce(reply([saved]))
      .mockResolvedValueOnce(reply(saved))
      .mockResolvedValueOnce(reply({ ...saved, status: "reviewed", note: null }))

    await expect(listShortlist(7)).resolves.toEqual([saved])
    await expect(
      saveShortlistEntry(7, 3, { status: "shortlisted", note: "Strong evidence." }),
    ).resolves.toEqual(saved)
    await expect(
      saveShortlistEntry(7, 3, { status: "reviewed" }),
    ).resolves.toMatchObject({ status: "reviewed", note: null })

    expect(fetchMock.mock.calls[0][0]).toBe("/api/recruiter/jobs/7/shortlist")
    expect(fetchMock.mock.calls[1][0]).toBe(
      "/api/recruiter/jobs/7/shortlist/3",
    )
    expect(fetchMock.mock.calls[1][1].method).toBe("POST")
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual({
      status: "shortlisted",
      note: "Strong evidence.",
    })
    expect(JSON.parse(fetchMock.mock.calls[2][1].body)).toEqual({
      status: "reviewed",
      note: null,
    })
  })

  it("rejects invalid IDs, statuses, and oversized notes before fetching", () => {
    expect(() => getJobPosting(0)).toThrow("A valid job ID must be a positive integer.")
    expect(() => getRankedCandidates("abc")).toThrow("A valid job ID must be a positive integer.")
    expect(() => getCandidateDetail(-1, 7)).toThrow("A valid candidate ID must be a positive integer.")
    expect(() => getCandidateDetail(3, 0)).toThrow("A valid job ID must be a positive integer.")
    expect(() => saveShortlistEntry(7, 3, { status: "hired" })).toThrow(
      "Choose a valid review status.",
    )
    expect(() => saveShortlistEntry(7, 3, { status: "new", note: 42 })).toThrow(
      "A review note must be text.",
    )
    expect(() => saveShortlistEntry(7, 3, {
      status: "new", note: "x".repeat(2001),
    })).toThrow("A review note cannot be longer than 2000 characters.")
    expect(() => saveShortlistEntry(7, 3, null)).toThrow("A review status is required.")
    expect(fetchMock).not.toHaveBeenCalled()
    expect(SHORTLIST_STATUS_VALUES).toEqual(["new", "reviewed", "shortlisted", "rejected"])
  })

  it("surfaces 403 and 422 failures as typed errors", async () => {
    fetchMock
      .mockResolvedValueOnce(reply({
        detail: "You do not have permission to access this resource.",
      }, 403))
      .mockResolvedValueOnce(reply({
        detail: [{
          loc: ["body", "required_skills", 0],
          msg: "String should have at most 80 characters",
        }],
      }, 422))

    await expect(listJobPostings()).rejects.toMatchObject({
      status: 403,
      message: "You do not have permission to access this resource.",
    })
    await expect(createJobPosting({ title: "x", description: "y" })).rejects.toMatchObject({
      status: 422,
      message: "required_skills.0: String should have at most 80 characters",
      issues: [{ loc: ["body", "required_skills", 0], msg: "String should have at most 80 characters" }],
    })
  })

  it("clears the session and emits expiry on a 401", async () => {
    localStorage.setItem("user", '{"role":"recruiter"}')
    const onExpired = vi.fn()
    window.addEventListener(SESSION_EXPIRED_EVENT, onExpired)
    fetchMock.mockResolvedValueOnce(reply({ detail: "Not authenticated" }, 401))

    await expect(listJobPostings()).rejects.toMatchObject({
      status: 401,
      message: "Your session has expired. Please sign in again.",
    })
    expect(localStorage.getItem("access_token")).toBe(null)
    expect(localStorage.getItem("user")).toBe(null)
    expect(onExpired).toHaveBeenCalledTimes(1)
    window.removeEventListener(SESSION_EXPIRED_EVENT, onExpired)
  })

  it("reports network, unreadable-body, and missing-token failures honestly", async () => {
    fetchMock.mockRejectedValueOnce(new TypeError("failed to fetch"))
    await expect(listJobPostings()).rejects.toMatchObject({
      status: 0,
      message: "Unable to reach the server. Check your connection and try again.",
    })

    fetchMock.mockResolvedValueOnce(reply("<html>Bad gateway</html>", 502))
    await expect(listJobPostings()).rejects.toMatchObject({
      status: 502,
      message: "The server returned an unreadable response. Please try again.",
    })

    localStorage.removeItem("access_token")
    await expect(listJobPostings()).rejects.toBeInstanceOf(RecruiterApiError)
    await expect(listJobPostings()).rejects.toMatchObject({
      status: 401,
      message: "Please sign in to access the recruiter workspace.",
    })
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it("stops an aborted request from becoming a network error", async () => {
    const abort = Object.assign(new Error("aborted"), { name: "AbortError" })
    fetchMock.mockRejectedValueOnce(abort)

    await expect(listJobPostings({ signal: new AbortController().signal })).rejects.toBe(abort)
  })
})
