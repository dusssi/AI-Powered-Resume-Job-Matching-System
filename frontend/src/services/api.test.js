import { beforeEach, describe, expect, it, vi } from "vitest"
import {
  getCurrentUser, getMatchedJobs, getMyResumes, getResume, loginUser,
  registerUser, uploadResume,
} from "./api"

// Build a fetch Response-like object. The body is always exposed
// through text(), matching how the API client reads responses so
// that empty, HTML, and non-JSON bodies can be handled safely.
function reply(body, status = 200) {
  return {
    status,
    ok: status >= 200 && status < 300,
    text: vi.fn().mockResolvedValue(body === undefined ? "" : JSON.stringify(body)),
  }
}

let fetchMock
beforeEach(() => {
  localStorage.setItem("access_token", "test-jwt")
  fetchMock = vi.fn().mockResolvedValue(reply({}))
  vi.stubGlobal("fetch", fetchMock)
})

describe("existing MVP API paths after environment-aware configuration", () => {
  it("keeps registration and login request bodies and endpoints", async () => {
    await registerUser("Candidate", "candidate@example.test", "password")
    await loginUser("candidate@example.test", "password")
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
      "/api/auth/register", "/api/auth/login",
    ])
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      name: "Candidate", email: "candidate@example.test", password: "password", role: "candidate",
    })
  })

  it("sends an explicitly selected recruiter role during public registration", async () => {
    await registerUser("Recruiter", "recruiter@example.test", "password", "recruiter")
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      name: "Recruiter", email: "recruiter@example.test", password: "password", role: "recruiter",
    })
  })

  it("keeps resume upload, history, detail, and matching endpoints", async () => {
    await uploadResume(new File(["%PDF-1.7"], "resume.pdf", { type: "application/pdf" }))
    await getMyResumes()
    await getResume(9)
    await getMatchedJobs(9, 5)
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
      "/api/resumes/upload", "/api/resumes/my", "/api/resumes/9",
      "/api/jobs/match/9?top_k=5",
    ])
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBe("Bearer test-jwt")
    expect(fetchMock.mock.calls[0][1].body.get("file").name).toBe("resume.pdf")
  })
})

describe("API error handling", () => {
  it("reports a readable error instead of a JSON parse failure on an empty error body", async () => {
    fetchMock.mockResolvedValueOnce(reply("", 500))
    await expect(
      registerUser("Candidate", "candidate@example.test", "password")
    ).rejects.toThrow("Registration failed")
  })

  it("reports a readable error when the server returns an HTML error page", async () => {
    fetchMock.mockResolvedValueOnce({
      status: 502,
      ok: false,
      text: async () => "<html><body>Bad Gateway</body></html>",
    })
    await expect(
      loginUser("candidate@example.test", "password")
    ).rejects.toThrow("Login failed")
  })

  it("surfaces the server's detail message when one is present", async () => {
    fetchMock.mockResolvedValueOnce(reply({ detail: "Email already registered" }, 400))
    await expect(
      registerUser("Candidate", "candidate@example.test", "password")
    ).rejects.toThrow("Email already registered")
  })

  it("reports network failures with a readable message", async () => {
    fetchMock.mockRejectedValueOnce(new TypeError("Failed to fetch"))
    await expect(
      registerUser("Candidate", "candidate@example.test", "password")
    ).rejects.toThrow("Unable to reach the server")
  })

  it("returns null for an empty successful response instead of throwing", async () => {
    fetchMock.mockResolvedValueOnce(reply(undefined, 204))
    await expect(getMyResumes()).resolves.toBe(null)
  })

  it("still returns parsed JSON on a successful response", async () => {
    fetchMock.mockResolvedValueOnce(reply({ access_token: "abc", token_type: "bearer" }))
    await expect(
      loginUser("candidate@example.test", "password")
    ).resolves.toEqual({ access_token: "abc", token_type: "bearer" })
  })
})

describe("session handling", () => {
  it("fetches the current user from /auth/me with the stored token", async () => {
    localStorage.setItem("access_token", "stored-jwt")
    fetchMock.mockResolvedValueOnce(
      reply({ user_id: 7, name: "Candidate", email: "candidate@example.test", role: "candidate" })
    )

    await expect(getCurrentUser()).resolves.toMatchObject({ user_id: 7, role: "candidate" })
    expect(fetchMock.mock.calls[0][0]).toBe("/api/auth/me")
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBe("Bearer stored-jwt")
  })

  it("clears the session and signals expiry on a 401 from an authenticated request", async () => {
    localStorage.setItem("access_token", "expired-jwt")
    localStorage.setItem("user", JSON.stringify({ user_id: 7, role: "candidate" }))
    const onExpired = vi.fn()
    window.addEventListener("auth:session-expired", onExpired)
    fetchMock.mockResolvedValueOnce(reply("", 401))

    await expect(getMyResumes()).rejects.toThrow()

    expect(localStorage.getItem("access_token")).toBe(null)
    expect(localStorage.getItem("user")).toBe(null)
    expect(onExpired).toHaveBeenCalledTimes(1)
    window.removeEventListener("auth:session-expired", onExpired)
  })

  it("does not signal session expiry when a public login attempt is rejected", async () => {
    localStorage.setItem("access_token", "still-there")
    const onExpired = vi.fn()
    window.addEventListener("auth:session-expired", onExpired)
    fetchMock.mockResolvedValueOnce(reply({ detail: "Invalid email or password." }, 401))

    await expect(loginUser("candidate@example.test", "wrong")).rejects.toThrow("Invalid email or password.")

    expect(localStorage.getItem("access_token")).toBe("still-there")
    expect(onExpired).not.toHaveBeenCalled()
    window.removeEventListener("auth:session-expired", onExpired)
  })
})
