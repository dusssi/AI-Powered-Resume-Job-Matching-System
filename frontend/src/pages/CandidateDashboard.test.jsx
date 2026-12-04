import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import CandidateDashboard from "./CandidateDashboard"
import * as api from "../services/api"
import * as skillGap from "../services/skillGapService"

vi.mock("../services/api", () => ({
  createApplication: vi.fn(),
  getJobDetails: vi.fn(),
  getMatchedJobs: vi.fn(),
  getMyApplications: vi.fn(),
  getMyResumes: vi.fn(),
  getResume: vi.fn(),
}))

vi.mock("../services/skillGapService", async (importOriginal) => ({
  ...(await importOriginal()),
  getSkillGap: vi.fn(),
  getLearningRecommendations: vi.fn(),
}))

const job = {
  external_id: "IN-PY-1",
  title: "Senior Python Developer",
  company: "TestCo",
  location: "Delhi",
  url: "https://jobs.example.test/IN-PY-1",
  semantic_score: 0.82,
  skill_match: 0.6,
  hybrid_score: 0.75,
  matched_skills: ["python"],
  description_summary:
    "We are hiring a senior Python developer to own our settlement platform and run production on-call \u2026",
  description_is_excerpt: true,
}

const jobDetails = {
  external_id: "IN-PY-1",
  title: "Senior Python Developer",
  company: "TestCo",
  location: "Delhi",
  url: "https://jobs.example.test/IN-PY-1",
  category: "IT Jobs",
  contract_time: "full_time",
  description: [
    "We are hiring a senior Python developer to own our settlement platform.",
    "Responsibilities:",
    "- Design and operate payment APIs in Python",
    "- Own PostgreSQL schema migrations",
    "Requirements: six years of backend experience.",
  ].join("\n"),
  description_source: "provider_excerpt",
  description_complete: false,
  description_characters: 210,
  excerpt_truncated: true,
  provider_details_supported: false,
  fallback_reason: "provider_details_not_supported",
  cached: false,
}

const gapOk = {
  status: "ok",
  resume_id: 9,
  user_id: 1,
  requested_external_id: "IN-PY-1",
  job: { external_id: "IN-PY-1", title: "Senior Python Developer", company: "TestCo", location: "Delhi", url: "https://jobs.example.test/IN-PY-1" },
  requirement_source: "job_description_skills",
  methodology: "Job skills were detected in the job description using the application's controlled skill vocabulary.",
  matched_skills: ["python"],
  missing_skills: ["docker"],
  candidate_skills: ["Python"],
  candidate_skill_count: 1,
  job_skill_count: 2,
  summary: "Compared 1 skills from your profile with 2 skills detected in the job description: 1 matched and 1 are new to your profile.",
}

function renderDashboard() {
  return render(
    <MemoryRouter initialEntries={["/dashboard?resume_id=9"]}>
      <Routes>
        <Route path="/dashboard" element={<CandidateDashboard />} />
      </Routes>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.setItem("access_token", "test-jwt")
  api.getMyResumes.mockResolvedValue({
    resumes: [
      {
        resume_id: 9,
        filename: "candidate.pdf",
        skills: ["python"],
        extracted_characters: 1200,
        uploaded_at: "2026-10-17T00:00:00",
      },
    ],
  })
  api.getResume.mockResolvedValue({
    resume_id: 9,
    filename: "candidate.pdf",
    skills: ["python"],
    extracted_characters: 1200,
    uploaded_at: "2026-10-17T00:00:00",
  })
  api.getMatchedJobs.mockResolvedValue({
    search_query: "Python Developer",
    matches: [job],
  })
  api.getMyApplications.mockResolvedValue([])
  api.getJobDetails.mockResolvedValue(jobDetails)
  api.createApplication.mockResolvedValue({
    id: 41,
    external_job_id: "IN-PY-1",
    resume_id: 9,
    status: "submitted",
    job_title: "Senior Python Developer",
    job_company: "TestCo",
    job_url: "https://jobs.example.test/IN-PY-1",
  })
  skillGap.getSkillGap.mockResolvedValue(gapOk)
  skillGap.getLearningRecommendations.mockResolvedValue({
    skill_count: 1,
    recommendations: [
      {
        skill: "docker",
        normalized_skill: "docker",
        resource: {
          title: "Docker documentation",
          provider: "Docker",
          url: "https://docs.docker.com/",
          type: "documentation",
          relevance: "Official Docker documentation.",
        },
        suggestion: null,
      },
    ],
  })
})

describe("candidate dashboard with skill gap (Phase 4)", () => {
  it("preserves the existing MVP flow: resumes, resume details and job matches", async () => {
    renderDashboard()

    expect(await screen.findByText("Your Uploaded Resumes")).toBeTruthy()
    expect(await screen.findByText("Senior Python Developer")).toBeTruthy()
    expect(api.getMatchedJobs).toHaveBeenCalledWith("9", 5)
    expect(api.getResume).toHaveBeenCalledWith("9")
    expect(screen.getByText("Python Developer")).toBeTruthy()
    expect(screen.getByText("75%")).toBeTruthy()
  })

  it("retries failed resume history without presenting a false empty state", async () => {
    api.getMyResumes
      .mockRejectedValueOnce(new Error("History service unavailable"))
      .mockResolvedValueOnce({ resumes: [{ resume_id: 9, filename: "candidate.pdf", skills: ["python"] }] })
    renderDashboard()

    expect(await screen.findByText("History service unavailable")).toBeTruthy()
    expect(screen.queryByText("No resumes uploaded yet")).toBeNull()
    expect(screen.queryByText("Resume #9")).toBeNull()
    expect(screen.getByText("0", { selector: "p" })).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))
    expect(await screen.findByText("Resume #9")).toBeTruthy()
    expect(api.getMyResumes).toHaveBeenCalledTimes(2)
  })

  it("preserves signed semantic values and bounds only the decorative bar", async () => {
    api.getMatchedJobs.mockResolvedValueOnce({
      search_query: "Python Developer",
      matches: [{ ...job, semantic_score: -0.2, skill_match: 0.6, hybrid_score: 0.04 }],
    })
    renderDashboard()

    expect(await screen.findByText("Senior Python Developer")).toBeTruthy()
    expect(screen.getByText("-20%")).toBeTruthy()
    expect(screen.getByText("60%")).toBeTruthy()
    expect(screen.getByText("4%")).toBeTruthy()
  })

  it("shows an honest empty state when the backend returns no matches", async () => {
    api.getMatchedJobs.mockResolvedValueOnce({ search_query: "Python Developer", matches: [] })
    renderDashboard()

    expect(await screen.findByText("No matching jobs found")).toBeTruthy()
    expect(screen.queryByText("75%")).toBeNull()
  })

  it("retries failed dashboard data through the existing API", async () => {
    api.getMatchedJobs
      .mockRejectedValueOnce(new Error("Temporary matching failure"))
      .mockResolvedValueOnce({ search_query: "Python Developer", matches: [job] })
    renderDashboard()

    expect(await screen.findByRole("alert")).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))
    expect(await screen.findByText("Senior Python Developer")).toBeTruthy()
    expect(api.getMatchedJobs).toHaveBeenCalledTimes(2)
  })

  it("opens the skill gap panel for a job and closes it again", async () => {
    renderDashboard()
    await screen.findByText("Senior Python Developer")

    const button = screen.getByRole("button", { name: "Skill gap analysis" })
    expect(button.getAttribute("aria-expanded")).toBe("false")

    fireEvent.click(button)

    const panel = await screen.findByRole("region", {
      name: "Skill gap analysis for Senior Python Developer",
    })
    // aria-controls must point at the rendered panel id.
    expect(screen.getByRole("button", { name: "Hide skill gap analysis" }).getAttribute("aria-controls")).toBe(
      panel.getAttribute("id"),
    )
    expect(screen.getByRole("button", { name: "Hide skill gap analysis" })).toBeTruthy()
    expect(within(panel).getByText("Matched skills")).toBeTruthy()
    expect(skillGap.getSkillGap).toHaveBeenCalledWith("9", "IN-PY-1", expect.anything())

    // The missing skill drives the recommendations request.
    await waitFor(() =>
      expect(skillGap.getLearningRecommendations).toHaveBeenCalledWith(["docker"], expect.anything()),
    )

    fireEvent.click(screen.getByRole("button", { name: "Hide skill gap analysis" }))
    await waitFor(() =>
      expect(screen.queryByRole("region", { name: /Skill gap analysis for/ })).toBeNull(),
    )
    expect(skillGap.getSkillGap).toHaveBeenCalledTimes(1)
  })

  it("shows the provider error state inside the panel without breaking the dashboard", async () => {
    skillGap.getSkillGap.mockRejectedValueOnce(
      new skillGap.SkillGapApiError(503, "Job provider is unavailable. Please try again later."),
    )
    renderDashboard()
    await screen.findByText("Senior Python Developer")

    fireEvent.click(screen.getByRole("button", { name: "Skill gap analysis" }))

    expect(
      await screen.findByRole("alert", { name: /Skill gap analysis failed/ }),
    ).toBeTruthy()
    // The rest of the dashboard is still rendered and usable.
    expect(screen.getByText("Senior Python Developer")).toBeTruthy()
    expect(screen.getByRole("button", { name: "Apply Now" })).toBeTruthy()
  })

  it("lets candidates request more matches through the results control", async () => {
    renderDashboard()
    await screen.findByText("Senior Python Developer")
    // The default stays five to preserve the MVP behaviour.
    expect(api.getMatchedJobs).toHaveBeenCalledWith("9", 5)

    fireEvent.change(screen.getByLabelText("Results to show"), {
      target: { value: "10" },
    })

    await waitFor(() =>
      expect(api.getMatchedJobs).toHaveBeenCalledWith("9", 10)
    )
  })

  it("keeps Apply Now usable and hides an unsafe provider URL", async () => {
    api.getMatchedJobs.mockResolvedValueOnce({
      search_query: "Python Developer",
      matches: [{ ...job, url: "javascript:alert(1)" }],
    })
    api.getJobDetails.mockResolvedValueOnce({ ...jobDetails, url: "javascript:alert(1)" })
    renderDashboard()

    expect(await screen.findByText("Senior Python Developer")).toBeTruthy()
    // Applying never depends on the provider URL.
    expect(screen.getByRole("button", { name: "Apply Now" })).toBeTruthy()

    fireEvent.click(screen.getByRole("button", { name: "Full job description" }))
    const dialog = await screen.findByRole("dialog")

    expect(within(dialog).getByText("Original advert link unavailable")).toBeTruthy()
    expect(within(dialog).queryByRole("link", { name: "Open original advert" })).toBeNull()
  })

  it("links each match to its honest job detail page", async () => {
    renderDashboard()
    await screen.findByText("Senior Python Developer")

    const titleLink = screen.getByRole("link", {
      name: "Senior Python Developer",
    })
    expect(titleLink.getAttribute("href")).toBe(
      "/jobs/IN-PY-1?resume_id=9"
    )
  })
})

describe("candidate dashboard apply flow", () => {
  it("submits through the existing applications endpoint and confirms it", async () => {
    renderDashboard()
    await screen.findByText("Senior Python Developer")

    fireEvent.click(screen.getByRole("button", { name: "Apply Now" }))

    await waitFor(() =>
      expect(api.createApplication).toHaveBeenCalledWith({
        external_job_id: "IN-PY-1",
        resume_id: 9,
        action: "apply",
      }),
    )
    expect(await screen.findByText("Application submitted.")).toBeTruthy()
    const applied = screen.getByRole("button", { name: "Applied" })
    expect(applied.disabled).toBe(true)
  })

  it("never marks the job applied before the backend confirms", async () => {
    let resolveSubmission
    api.createApplication.mockImplementation(
      () => new Promise((resolve) => { resolveSubmission = resolve }),
    )
    renderDashboard()
    await screen.findByText("Senior Python Developer")

    fireEvent.click(screen.getByRole("button", { name: "Apply Now" }))

    // While the request is in flight the action must not claim success.
    expect(await screen.findByRole("button", { name: "Submitting" })).toBeTruthy()
    expect(screen.queryByText("Application submitted.")).toBeNull()

    resolveSubmission({ id: 41, external_job_id: "IN-PY-1", status: "submitted" })

    expect(await screen.findByText("Application submitted.")).toBeTruthy()
  })

  it("prevents duplicate submissions while a request is pending", async () => {
    let resolveSubmission
    api.createApplication.mockImplementation(
      () => new Promise((resolve) => { resolveSubmission = resolve }),
    )
    renderDashboard()
    await screen.findByText("Senior Python Developer")

    const button = screen.getByRole("button", { name: "Apply Now" })
    fireEvent.click(button)
    fireEvent.click(button)
    fireEvent.click(button)

    await waitFor(() => expect(api.createApplication).toHaveBeenCalledTimes(1))

    resolveSubmission({ id: 41, external_job_id: "IN-PY-1", status: "submitted" })
    expect(await screen.findByRole("button", { name: "Applied" })).toBeTruthy()
    expect(api.createApplication).toHaveBeenCalledTimes(1)
  })

  it("shows the backend error and keeps the job actionable", async () => {
    api.createApplication.mockRejectedValueOnce(
      new Error("Unable to reach the server. Check your connection and try again."),
    )
    renderDashboard()
    await screen.findByText("Senior Python Developer")

    fireEvent.click(screen.getByRole("button", { name: "Apply Now" }))

    expect(
      await screen.findByText(
        "Unable to reach the server. Check your connection and try again.",
      ),
    ).toBeTruthy()
    expect(screen.getByRole("button", { name: "Apply Now" })).toBeTruthy()
    expect(screen.queryByText("Application submitted.")).toBeNull()
  })

  it("treats a backend duplicate response as already applied", async () => {
    api.createApplication.mockRejectedValueOnce(
      new Error("This job is already saved or tracked."),
    )
    renderDashboard()
    await screen.findByText("Senior Python Developer")

    fireEvent.click(screen.getByRole("button", { name: "Apply Now" }))

    expect(
      await screen.findByText("You have already applied to this job."),
    ).toBeTruthy()
    expect(screen.getByRole("button", { name: "Applied" }).disabled).toBe(true)
  })

  it("shows an already applied job from history as not actionable", async () => {
    api.getMyApplications.mockResolvedValueOnce([
      { id: 3, external_job_id: "IN-PY-1", status: "submitted" },
    ])
    renderDashboard()
    await screen.findByText("Senior Python Developer")

    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Applied" }).disabled).toBe(true),
    )
    expect(api.createApplication).not.toHaveBeenCalled()
  })

  it("keeps a saved job actionable so saving can still become applying", async () => {
    api.getMyApplications.mockResolvedValueOnce([
      { id: 4, external_job_id: "IN-PY-1", status: "saved" },
    ])
    renderDashboard()
    await screen.findByText("Senior Python Developer")

    expect(await screen.findByText("Saved")).toBeTruthy()
    expect(screen.getByRole("button", { name: "Apply Now" }).disabled).toBe(false)
  })

  it("summarises the advert without claiming the description is complete", async () => {
    renderDashboard()
    await screen.findByText("Senior Python Developer")

    expect(screen.getByText("Job summary")).toBeTruthy()
    expect(screen.getByText(/We are hiring a senior Python developer/)).toBeTruthy()
    expect(screen.getByText("Provider excerpt of the advert")).toBeTruthy()
  })
})

describe("full job description dialog", () => {
  it("loads the stored advert and labels a provider excerpt honestly", async () => {
    renderDashboard()
    await screen.findByText("Senior Python Developer")

    fireEvent.click(screen.getByRole("button", { name: "Full job description" }))

    const dialog = await screen.findByRole("dialog")
    expect(api.getJobDetails).toHaveBeenCalledWith("IN-PY-1", "9")
    expect(within(dialog).getByText("Provider excerpt")).toBeTruthy()
    expect(
      within(dialog).getByText(/publishes only a shortened excerpt/i),
    ).toBeTruthy()
    expect(within(dialog).getByText("Responsibilities:")).toBeTruthy()
    expect(
      within(dialog).getByText("Design and operate payment APIs in Python"),
    ).toBeTruthy()
    expect(
      within(dialog).getByRole("link", { name: "Open original advert" }).getAttribute("href"),
    ).toBe("https://jobs.example.test/IN-PY-1")
  })

  it("applies from inside the dialog and reflects the confirmed state", async () => {
    renderDashboard()
    await screen.findByText("Senior Python Developer")

    fireEvent.click(screen.getByRole("button", { name: "Full job description" }))
    const dialog = await screen.findByRole("dialog")
    fireEvent.click(within(dialog).getByRole("button", { name: "Apply Now" }))

    await waitFor(() => expect(api.createApplication).toHaveBeenCalledTimes(1))
    expect(await within(dialog).findByRole("button", { name: "Applied" })).toBeTruthy()
  })

  it("shows the description error state and retries", async () => {
    api.getJobDetails.mockRejectedValueOnce(
      new Error("Failed to load the job description"),
    )
    renderDashboard()
    await screen.findByText("Senior Python Developer")

    fireEvent.click(screen.getByRole("button", { name: "Full job description" }))
    const dialog = await screen.findByRole("dialog")

    expect(
      await within(dialog).findByText("Failed to load the job description"),
    ).toBeTruthy()
    fireEvent.click(within(dialog).getByRole("button", { name: "Try again" }))

    await waitFor(() => expect(api.getJobDetails).toHaveBeenCalledTimes(2))
    expect(await within(dialog).findByText("Responsibilities:")).toBeTruthy()
  })

  it("closes on Escape", async () => {
    renderDashboard()
    await screen.findByText("Senior Python Developer")

    fireEvent.click(screen.getByRole("button", { name: "Full job description" }))
    await screen.findByRole("dialog")

    fireEvent.keyDown(document, { key: "Escape" })

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull())
  })
})
