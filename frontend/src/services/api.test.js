import { beforeEach, describe, expect, it, vi } from "vitest"
import {
  analyzeJobDescription,
  analyzeSkillGap,
  getResumeEvidence,
  restoreResumeVersion,
  approveResumeVersion,
  createApplication,
  listResumeVersions,
  createCopilotConversation,
  analyzeResumeATS,
  deleteCopilotConversation,
  getCopilotConversation,
  getCopilotConversations,
  getCurrentUser,
  getJobDetails,
  getMatchedJobs,
  getMyResumes,
  getMyApplications,
  getAvailableJobs,
  getRecruiterApplications,
  getResume,
  getResumeReview,
  loginUser,
  registerUser,
  previewResumeDraft,
  previewResumePdf,
  previewVersionPdf,
  saveResumeVersion,
  sendCopilotMessage,
  updateMyApplication,
  updateRecruiterApplication,
  uploadResume,
} from "./api"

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

describe("API client", () => {
  it("registers a local candidate account through the API", async () => {
    await registerUser({ name: "Candidate", email: "candidate@example.test", password: "secret123" })
    expect(fetchMock.mock.calls[0][0]).toBe("/api/auth/register")
    expect(fetchMock.mock.calls[0][1].method).toBe("POST")
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      name: "Candidate", email: "candidate@example.test", password: "secret123",
    })
  })

  it("logs into the local API and sends credentials as JSON", async () => {
    await loginUser({ email: "candidate@example.test", password: "secret123" })
    expect(fetchMock.mock.calls[0][0]).toBe("/api/auth/login")
    expect(fetchMock.mock.calls[0][1].method).toBe("POST")
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      email: "candidate@example.test", password: "secret123",
    })
  })

  it("keeps resume upload, history, detail, review, and matching endpoints", async () => {
    await uploadResume(new File(["%PDF-1.7"], "resume.pdf", { type: "application/pdf" }))
    await getMyResumes()
    await getResume(9)
    await getResumeReview(9)
    await getMatchedJobs(9, 5)
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
      "/api/resumes/upload", "/api/resumes/my", "/api/resumes/9", "/api/resumes/9/review", "/api/jobs/match/9?top_k=5",
    ])
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBe("Bearer test-jwt")
    expect(fetchMock.mock.calls[0][1].body.get("file").name).toBe("resume.pdf")
  })

  it("gets the current user with the stored token", async () => {
    await getCurrentUser()
    expect(fetchMock.mock.calls[0][0]).toBe("/api/auth/me")
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBe("Bearer test-jwt")
  })

  it("loads one matched job's advert details scoped to the resume", async () => {
    await getJobDetails("3987216053", 9)

    expect(fetchMock.mock.calls[0][0]).toBe(
      "/api/jobs/3987216053/details?resume_id=9",
    )
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBe("Bearer test-jwt")
  })

  it("encodes external job ids in the details path", async () => {
    await getJobDetails("a/b c", 9)

    expect(fetchMock.mock.calls[0][0]).toBe(
      "/api/jobs/a%2Fb%20c/details?resume_id=9",
    )
  })

  it("uses authenticated conversation and chat endpoints", async () => {
    await getCopilotConversations()
    await createCopilotConversation("Career plan")
    await getCopilotConversation(7)
    await sendCopilotMessage(7, "Summarize my resume")
    await deleteCopilotConversation(7)

    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
      "/api/copilot/conversations",
      "/api/copilot/conversations",
      "/api/copilot/conversations/7?limit=50",
      "/api/copilot/chat",
      "/api/copilot/conversations/7",
    ])
    expect(fetchMock.mock.calls.every(([, options]) => options.headers.Authorization === "Bearer test-jwt")).toBe(true)
    expect(JSON.parse(fetchMock.mock.calls[3][1].body)).toEqual({
      conversation_id: 7,
      message: "Summarize my resume",
    })
    expect(fetchMock.mock.calls[4][1].method).toBe("DELETE")
  })

  it("sends ATS analysis with the authenticated token", async () => {
    await analyzeResumeATS({
      resumeId: "7",
      jobDescription: "A detailed job description for an engineering role.",
    })
    expect(fetchMock.mock.calls[0][0]).toBe("/api/ats/analyze")
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBe("Bearer test-jwt")
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      resume_id: 7,
      job_description: "A detailed job description for an engineering role.",
    })
  })

  it("uses authenticated resume preview, version, and approval endpoints", async () => {
    await previewResumeDraft({ sourceResumeId: "7", jobDescription: "A long enough job description." })
    await listResumeVersions(7)
    await saveResumeVersion({
      sourceResumeId: "7",
      jobDescription: "A long enough job description.",
      variantName: "Backend",
      sections: [{ heading: "Experience", items: [{ text: "Built APIs." }] }],
      templateId: "modern_minimal",
    })
    await approveResumeVersion(4, true)
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
      "/api/resume-versions/preview",
      "/api/resume-versions?source_resume_id=7",
      "/api/resume-versions",
      "/api/resume-versions/4/approve",
    ])
    expect(JSON.parse(fetchMock.mock.calls[0][1].body).source_resume_id).toBe(7)
    expect(JSON.parse(fetchMock.mock.calls[2][1].body).variant_name).toBe("Backend")
    expect(JSON.parse(fetchMock.mock.calls[2][1].body).template_id).toBe("modern_minimal")
    expect(JSON.parse(fetchMock.mock.calls[3][1].body)).toEqual({
      confirm_reviewed_statements: true,
    })
  })

  it("uses owner-scoped candidate and recruiter application endpoints", async () => {
    await getMyApplications()
    await getAvailableJobs()
    await createApplication({ job_posting_id: 3, action: "apply" })
    await updateMyApplication(8, { status: "withdrawn" })
    await getRecruiterApplications()
    await updateRecruiterApplication(8, "interview")

    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
      "/api/applications",
      "/api/applications/available-jobs",
      "/api/applications",
      "/api/applications/8",
      "/api/recruiter/applications",
      "/api/recruiter/applications/8",
    ])
    expect(fetchMock.mock.calls.every(([, options]) => options.headers.Authorization === "Bearer test-jwt")).toBe(true)
    expect(JSON.parse(fetchMock.mock.calls[2][1].body)).toEqual({
      job_posting_id: 3,
      action: "apply",
    })
    expect(JSON.parse(fetchMock.mock.calls[5][1].body)).toEqual({ status: "interview" })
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

  it("requests the server-rendered draft PDF with auth and reads parity headers", async () => {
    const blob = new Blob(["%PDF-1.7"], { type: "application/pdf" })
    fetchMock.mockResolvedValue({
      status: 200,
      ok: true,
      blob: vi.fn().mockResolvedValue(blob),
      headers: {
        get: (name) => ({
          "X-Resume-Sha256": "b".repeat(64),
          "X-Resume-Pages": "1",
          "X-Resume-Tier": "2",
          "X-Resume-Adjustments": JSON.stringify([
            { section: "PROJECTS", index: 1, reason: "omitted_low_relevance" },
          ]),
          "X-Resume-Summary-Source": "deterministic",
        }[name] || null),
      },
    })

    const result = await previewResumePdf({
      sourceResumeId: "7",
      jobDescription: "A long enough job description.",
    })

    expect(fetchMock.mock.calls[0][0]).toBe("/api/resume-versions/preview.pdf")
    expect(fetchMock.mock.calls[0][1].method).toBe("POST")
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBe("Bearer test-jwt")
    expect(result.pages).toBe(1)
    expect(result.sha256).toBe("b".repeat(64))
    expect(result.tier).toBe(2)
    expect(result.adjustments).toHaveLength(1)
    expect(result.blob).toBe(blob)
  })

  it("surfaces overflow details from a rejected PDF preview", async () => {
    fetchMock.mockResolvedValue({
      status: 422,
      ok: false,
      text: vi.fn().mockResolvedValue(JSON.stringify({
        detail: {
          status: "overflow",
          message: "The protected sections cannot fit on a single A4 page.",
          protected_sections: ["EDUCATION"],
        },
      })),
      headers: { get: () => null },
    })

    await expect(previewVersionPdf(9)).rejects.toMatchObject({
      message: "The protected sections cannot fit on a single A4 page.",
    })
  })
})

describe("resume AI lab intelligence endpoints", () => {
  it("posts analyze-jd, skill-gap, reads evidence and restores versions", async () => {
    fetchMock.mockResolvedValue(reply({ status: "ok" }))

    await analyzeJobDescription({ sourceResumeId: "7", jobDescription: "A long enough job description for analysis." })
    await analyzeSkillGap({
      sourceResumeId: "7",
      requiredSkills: ["python"],
      preferredSkills: [],
      contextualSkills: [],
    })
    await analyzeSkillGap({ sourceResumeId: "7", jobDescription: "A long enough job description for analysis." })
    await getResumeEvidence({ sourceResumeId: "7" })
    await restoreResumeVersion(4)

    expect(fetchMock.mock.calls.map(([url, init]) => [url, init.method ?? "GET"])).toEqual([
      ["/api/resume-versions/analyze-jd", "POST"],
      ["/api/resume-versions/skill-gap", "POST"],
      ["/api/resume-versions/skill-gap", "POST"],
      ["/api/resume-versions/evidence?source_resume_id=7", "GET"],
      ["/api/resume-versions/4/restore", "POST"],
    ])
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      source_resume_id: 7,
      job_description: "A long enough job description for analysis.",
    })
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual({
      source_resume_id: 7,
      required_skills: ["python"],
      preferred_skills: [],
      contextual_skills: [],
    })
    expect(JSON.parse(fetchMock.mock.calls[2][1].body)).toEqual({
      source_resume_id: 7,
      job_description: "A long enough job description for analysis.",
    })
    expect(fetchMock.mock.calls.every(([, init]) => init.headers.Authorization === "Bearer test-jwt")).toBe(true)
  })
})
