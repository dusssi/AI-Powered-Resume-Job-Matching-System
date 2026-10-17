import { beforeEach, describe, expect, it, vi } from "vitest"
import {
  getMatchedJobs, getMyResumes, getResume, loginUser, registerUser, uploadResume,
} from "./api"

let fetchMock
beforeEach(() => {
  localStorage.setItem("access_token", "test-jwt")
  fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({}) })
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
      name: "Candidate", email: "candidate@example.test", password: "password",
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
