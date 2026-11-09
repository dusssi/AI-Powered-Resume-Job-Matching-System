import { beforeEach, describe, expect, it, vi } from "vitest"
import {
  getLearningRecommendations,
  getSkillGap,
  getSkillGapHistory,
  SkillGapApiError,
} from "./skillGapService"

let fetchMock

beforeEach(() => {
  localStorage.clear()
  fetchMock = vi.fn().mockResolvedValue({ ok: true, text: async () => "{}" })
  vi.stubGlobal("fetch", fetchMock)
})

describe("skill gap service", () => {
  it("posts the selected job id to the skill-gap analysis endpoint", async () => {
    localStorage.setItem("access_token", "test-jwt")
    await getSkillGap(9, "IN-PY-1")

    expect(fetchMock).toHaveBeenCalledTimes(1)
    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe("/api/jobs/skill-gap/9")
    expect(options.method).toBe("POST")
    expect(JSON.parse(options.body)).toEqual({ job_external_id: "IN-PY-1" })
    expect(options.headers.Authorization).toBe("Bearer test-jwt")
  })

  it("keeps special characters in the job id inside the JSON body", async () => {
    localStorage.setItem("access_token", "test-jwt")
    await getSkillGap(9, "IN/odd id")
    expect(fetchMock.mock.calls[0][0]).toBe("/api/jobs/skill-gap/9")
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ job_external_id: "IN/odd id" })
  })

  it("loads persisted skill-gap history for the selected resume", async () => {
    localStorage.setItem("access_token", "test-jwt")
    await getSkillGapHistory(9)
    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe("/api/jobs/skill-gap/9/history?limit=20")
    expect(options.method).toBe("GET")
  })

  it("posts the missing skills to the recommendations endpoint", async () => {
    localStorage.setItem("access_token", "test-jwt")
    await getLearningRecommendations(["docker", "kubernetes"])

    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe("/api/learning/recommendations")
    expect(options.method).toBe("POST")
    expect(JSON.parse(options.body)).toEqual({
      skills: ["docker", "kubernetes"],
    })
    expect(options.headers["Content-Type"]).toBe("application/json")
  })

  it("requires a stored token", async () => {
    await expect(getSkillGap(9, "IN-PY-1")).rejects.toMatchObject({
      status: 401,
    })
    await expect(getLearningRecommendations([])).rejects.toBeInstanceOf(SkillGapApiError)
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it("maps server detail strings to the error message", async () => {
    localStorage.setItem("access_token", "test-jwt")
    fetchMock.mockResolvedValueOnce({
      ok: false,
      status: 404,
      text: async () => JSON.stringify({ detail: "Resume not found for this user." }),
    })

    const error = await getSkillGap(9, "IN-PY-1").catch((err) => err)

    expect(error).toBeInstanceOf(SkillGapApiError)
    expect(error.status).toBe(404)
    expect(error.message).toBe("Resume not found for this user.")
  })

  it("maps 401 to a session-expiry message", async () => {
    localStorage.setItem("access_token", "test-jwt")
    fetchMock.mockResolvedValueOnce({
      ok: false,
      status: 401,
      text: async () => JSON.stringify({ detail: "Not authenticated" }),
    })

    const error = await getSkillGap(9, "IN-PY-1").catch((err) => err)

    expect(error.status).toBe(401)
    expect(error.message).toBe("Your session has expired. Please sign in again.")
  })

  it("keeps provider outages (503) distinct from network failures (0)", async () => {
    localStorage.setItem("access_token", "test-jwt")

    fetchMock.mockResolvedValueOnce({
      ok: false,
      status: 503,
      text: async () =>
        JSON.stringify({ detail: "Job provider is unavailable. Please try again later." }),
    })
    const providerError = await getSkillGap(9, "IN-PY-1").catch((err) => err)
    expect(providerError.status).toBe(503)
    expect(providerError.message).toBe(
      "Job provider is unavailable. Please try again later.",
    )

    fetchMock.mockRejectedValueOnce(new TypeError("network down"))
    const networkError = await getSkillGap(9, "IN-PY-1").catch((err) => err)
    expect(networkError.status).toBe(0)
    expect(networkError.message).toContain("Unable to reach the server")
  })

  it("treats an unreadable response body as an error", async () => {
    localStorage.setItem("access_token", "test-jwt")
    fetchMock.mockResolvedValueOnce({
      ok: true,
      status: 200,
      text: async () => "not-json",
    })

    const error = await getSkillGap(9, "IN-PY-1").catch((err) => err)
    expect(error).toBeInstanceOf(SkillGapApiError)
    expect(error.message).toContain("unreadable response")
  })
})
