import { beforeEach, describe, expect, it, vi } from "vitest"
import { getCurrentUser, getMatchedJobs, getMyResumes, getResume, loginUser, registerUser, uploadResume } from "./api"

function reply(body, status = 200, raw = false) {
  return {
    status,
    ok: status >= 200 && status < 300,
    text: vi.fn().mockResolvedValue(body === undefined ? "" : raw ? body : JSON.stringify(body)),
  }
}
let fetchMock
beforeEach(() => {
  localStorage.clear()
  localStorage.setItem("access_token", "test-jwt")
  fetchMock = vi.fn().mockResolvedValue(reply({}))
  vi.stubGlobal("fetch", fetchMock)
})

describe("local JWT API client", () => {
  it("registers candidates without sending role metadata", async () => {
    await registerUser({ name: "Candidate", email: "candidate@example.test", password: "password" })
    expect(fetchMock.mock.calls[0][0]).toBe("/api/auth/register")
    expect(fetchMock.mock.calls[0][1].method).toBe("POST")
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      name: "Candidate", email: "candidate@example.test", password: "password",
    })
  })

  it("logs in through the local JWT endpoint", async () => {
    await loginUser({ email: "candidate@example.test", password: "password" })
    expect(fetchMock.mock.calls[0][0]).toBe("/api/auth/login")
    expect(fetchMock.mock.calls[0][1].method).toBe("POST")
  })

  it("keeps resume upload, history, detail, and matching endpoints", async () => {
    await uploadResume(new File(["%PDF-1.7"], "resume.pdf", { type: "application/pdf" }))
    await getMyResumes()
    await getResume(9)
    await getMatchedJobs(9, 5)
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
      "/api/resumes/upload", "/api/resumes/my", "/api/resumes/9", "/api/jobs/match/9?top_k=5",
    ])
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBe("Bearer test-jwt")
    expect(fetchMock.mock.calls[0][1].body.get("file").name).toBe("resume.pdf")
  })

  it("gets the current user with the stored token", async () => {
    await getCurrentUser()
    expect(fetchMock.mock.calls[0][0]).toBe("/api/auth/me")
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBe("Bearer test-jwt")
  })

  it("rejects authenticated requests without a token", async () => {
    localStorage.removeItem("access_token")
    await expect(getMyResumes()).rejects.toThrow(/logged in/i)
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it("surfaces JSON API errors clearly", async () => {
    fetchMock.mockResolvedValueOnce(reply({ detail: "Email already registered" }, 400))
    await expect(getMyResumes()).rejects.toThrow("Email already registered")
  })

  it("handles empty and non-JSON error bodies", async () => {
    fetchMock.mockResolvedValueOnce(reply("", 500, true))
    await expect(getMyResumes()).rejects.toThrow(/failed to fetch resumes/i)
    fetchMock.mockResolvedValueOnce(reply("<html>Bad Gateway</html>", 502, true))
    await expect(getMyResumes()).rejects.toThrow(/failed to fetch resumes/i)
  })

  it("signals expiry only for an authenticated 401", async () => {
    const onExpired = vi.fn()
    window.addEventListener("auth:session-expired", onExpired)
    fetchMock.mockResolvedValueOnce(reply({ detail: "Expired" }, 401))
    await expect(getMyResumes()).rejects.toThrow("Expired")
    expect(localStorage.getItem("access_token")).toBeNull()
    expect(onExpired).toHaveBeenCalledTimes(1)
    window.removeEventListener("auth:session-expired", onExpired)
  })
})
