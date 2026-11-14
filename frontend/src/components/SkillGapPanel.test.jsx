import { beforeEach, describe, expect, it, vi } from "vitest"
import { render, screen, waitFor, within } from "@testing-library/react"
import { fireEvent } from "@testing-library/react"
import SkillGapPanel from "./SkillGapPanel"
import * as service from "../services/skillGapService"
import { saveLearningItem } from "../services/learningProgressService"

vi.mock("../services/skillGapService", async (importOriginal) => ({
  ...(await importOriginal()),
  getSkillGap: vi.fn(),
  getLearningRecommendations: vi.fn(),
}))

vi.mock("../services/learningProgressService", () => ({
  saveLearningItem: vi.fn(),
}))

const job = {
  external_id: "IN-PY-1",
  title: "Senior Python Developer",
  company: "TestCo",
  location: "Delhi",
  url: "https://jobs.example.test/IN-PY-1",
}

const gapOk = {
  status: "ok",
  resume_id: 9,
  user_id: 1,
  requested_external_id: "IN-PY-1",
  job: { external_id: "IN-PY-1", title: "Senior Python Developer", company: "TestCo", location: "Delhi", url: "https://jobs.example.test/IN-PY-1" },
  requirement_source: "job_description_skills",
  methodology: "Job skills were detected in the job description using the application's controlled skill vocabulary.",
  matched_skills: ["python", "sql"],
  missing_skills: ["docker", "kubernetes"],
  underrepresented_skills: [],
  candidate_skills: ["Python", "SQL", "Git"],
  candidate_skill_count: 3,
  job_skill_count: 4,
  summary: "Compared 3 skills from your profile with 4 skills detected in the job description: 2 matched and 2 are new to your profile.",
}

const recs = [
  {
    skill: "docker",
    normalized_skill: "docker",
    resource: {
      title: "Docker documentation",
      provider: "Docker",
      url: "https://docs.docker.com/",
      type: "documentation",
      relevance: "Official Docker documentation for containers, images and the CLI.",
    },
    suggestion: null,
  },
  {
    skill: "kubernetes",
    normalized_skill: "kubernetes",
    resource: null,
    suggestion: "No curated learning resource is available for kubernetes yet. Look for the official documentation or a structured course on this topic.",
  },
]

function renderPanel() {
  return render(<SkillGapPanel job={job} resumeId={9} />)
}

const region = (name) => screen.findByRole("region", { name })

beforeEach(() => {
  vi.resetAllMocks()
})

describe("SkillGapPanel", () => {
  it("loads the gap for the selected job and then recommendations for exactly the missing skills", async () => {
    service.getSkillGap.mockResolvedValue(gapOk)
    service.getLearningRecommendations.mockResolvedValue({ skill_count: 2, recommendations: recs })
    renderPanel()

    expect(await screen.findByRole("status", { name: /Analyzing skills for Senior Python Developer/ })).toBeTruthy()

    const panel = await region("Skill gap analysis for Senior Python Developer")
    expect(within(panel).getByText("Matched skills")).toBeTruthy()
    expect(within(panel).getByText("Missing skills")).toBeTruthy()
    expect(within(panel).getByText(/controlled skill vocabulary/)).toBeTruthy()

    await waitFor(() =>
      expect(service.getLearningRecommendations).toHaveBeenCalledWith(
        ["docker", "kubernetes"],
        expect.anything(), // { signal }
      ),
    )

    // Verified resource: title as external link, provider, type, relevance.
    const dockerLink = await within(panel).findByRole("link", { name: "Docker documentation" })
    expect(dockerLink.getAttribute("href")).toBe("https://docs.docker.com/")
    expect(dockerLink.getAttribute("target")).toBe("_blank")
    expect(dockerLink.getAttribute("rel")).toBe("noopener noreferrer")
    expect(within(panel).getByText(/Docker · Official documentation/)).toBeTruthy()
    expect(within(panel).getByText(/Official Docker documentation for containers/)).toBeTruthy()
  })

  it("shows a no-verified-resource message instead of an invented link", async () => {
    service.getSkillGap.mockResolvedValue(gapOk)
    service.getLearningRecommendations.mockResolvedValue({ skill_count: 2, recommendations: recs })
    renderPanel()

    const panel = await region("Skill gap analysis for Senior Python Developer")
    const noResource = await within(panel).findByText(
      "No verified learning resource is available for this skill yet.",
    )
    const item = noResource.closest("li")
    expect(item).toBeTruthy()
    expect(within(item).queryByRole("link")).toBeNull()
  })

  it("requests the gap with the resume id and the job external id", async () => {
    service.getSkillGap.mockResolvedValue(gapOk)
    service.getLearningRecommendations.mockResolvedValue({ skill_count: 2, recommendations: recs })
    renderPanel()

    await region("Skill gap analysis for Senior Python Developer")
    expect(service.getSkillGap).toHaveBeenCalledTimes(1)
    expect(service.getSkillGap.mock.calls[0][0]).toBe(9)
    expect(service.getSkillGap.mock.calls[0][1]).toBe("IN-PY-1")
  })

  it("handles a job the provider no longer returns with a retry", async () => {
    const unavailable = {
      ...gapOk,
      status: "job_unavailable",
      job: null,
      requirement_source: null,
      methodology: null,
      matched_skills: [],
      missing_skills: [],
      job_skill_count: 0,
      summary: "The selected job could not be verified in the job provider's current results, so its requirements are unavailable. Re-run job matching and select the job again.",
    }
    service.getSkillGap
      .mockResolvedValueOnce(unavailable)
      .mockResolvedValueOnce(gapOk)
    service.getLearningRecommendations.mockResolvedValue({ skill_count: 2, recommendations: recs })
    renderPanel()

    const status = await screen.findByRole("status", { name: /Job requirements unavailable/ })
    expect(within(status).getByText(/could not be verified/)).toBeTruthy()
    expect(service.getLearningRecommendations).not.toHaveBeenCalled()

    fireEvent.click(within(status).getByRole("button", { name: "Try again" }))
    await region("Skill gap analysis for Senior Python Developer")
    expect(service.getSkillGap).toHaveBeenCalledTimes(2)
  })

  it("shows the error state with a retry that re-requests the gap", async () => {
    service.getSkillGap
      .mockRejectedValueOnce(new service.SkillGapApiError(503, "Job provider is unavailable. Please try again later."))
      .mockResolvedValueOnce(gapOk)
    service.getLearningRecommendations.mockResolvedValue({ skill_count: 2, recommendations: recs })
    renderPanel()

    const alert = await screen.findByRole("alert", { name: /Skill gap analysis failed/ })
    expect(within(alert).getByText("Job provider is unavailable. Please try again later.")).toBeTruthy()

    fireEvent.click(within(alert).getByRole("button", { name: "Try again" }))
    await region("Skill gap analysis for Senior Python Developer")
    expect(service.getSkillGap).toHaveBeenCalledTimes(2)
  })

  it("reports no-requirements jobs without requesting recommendations", async () => {
    const noReq = {
      ...gapOk,
      status: "no_requirements",
      matched_skills: [],
      missing_skills: [],
      job_skill_count: 0,
      summary: "The job was found, but no recognized skills were detected in its description, so a skill gap cannot be calculated for it.",
    }
    service.getSkillGap.mockResolvedValue(noReq)
    renderPanel()

    const panel = await region("Skill gap analysis for Senior Python Developer")
    expect(within(panel).getByText(/no recognized skills were detected/)).toBeTruthy()
    expect(within(panel).queryByRole("link", { name: "Try again" })).toBeNull()
    expect(service.getLearningRecommendations).not.toHaveBeenCalled()
  })

  it("tells candidates with an empty profile that every detected job skill is new", async () => {
    const emptyProfile = {
      ...gapOk,
      candidate_skills: [],
      candidate_skill_count: 0,
      summary: "Your profile has no skills yet, so all 4 skills detected in the job description appear as new. Add skills to your profile to refine this analysis.",
    }
    service.getSkillGap.mockResolvedValue(emptyProfile)
    service.getLearningRecommendations.mockResolvedValue({ skill_count: 2, recommendations: recs })
    renderPanel()

    const panel = await region("Skill gap analysis for Senior Python Developer")
    expect(within(panel).getByText(/no skills yet/)).toBeTruthy()
    const profileLink = within(panel).getByRole("link", { name: "Add skills in your profile" })
    expect(profileLink.getAttribute("href")).toBe("/profile")
  })

  it("does not request recommendations when nothing is missing", async () => {
    const fullMatch = { ...gapOk, matched_skills: ["docker", "kubernetes"], missing_skills: [], summary: "Compared 3 skills from your profile with 4 skills detected in the job description: 4 matched and 0 are new to your profile." }
    service.getSkillGap.mockResolvedValue(fullMatch)
    renderPanel()

    const panel = await region("Skill gap analysis for Senior Python Developer")
    expect(within(panel).getByText(/No missing skills/)).toBeTruthy()
    await waitFor(() => expect(service.getLearningRecommendations).not.toHaveBeenCalled())
  })

  it("surfaces recommendation failures with a recommendations-only retry", async () => {
    service.getSkillGap.mockResolvedValue(gapOk)
    service.getLearningRecommendations
      .mockRejectedValueOnce(new service.SkillGapApiError(0, "Unable to reach the server. Check your connection and try again."))
      .mockResolvedValueOnce({ skill_count: 2, recommendations: recs })
    renderPanel()

    const panel = await region("Skill gap analysis for Senior Python Developer")
    const alert = await within(panel).findByRole("alert")
    expect(alert).toBeTruthy()

    fireEvent.click(within(panel).getByRole("button", { name: "Retry recommendations" }))
    await within(panel).findByRole("link", { name: "Docker documentation" })
    expect(service.getLearningRecommendations).toHaveBeenCalledTimes(2)
    // The gap itself is not re-fetched.
    expect(service.getSkillGap).toHaveBeenCalledTimes(1)
  })

  it("saves a curated recommendation to the learning plan", async () => {
    service.getSkillGap.mockResolvedValue(gapOk)
    service.getLearningRecommendations.mockResolvedValue({ skill_count: 2, recommendations: recs })
    saveLearningItem.mockResolvedValueOnce({ id: 5, skill: "docker", status: "saved" })
    renderPanel()

    const panel = await region("Skill gap analysis for Senior Python Developer")
    const saveButton = await within(panel).findByRole("button", { name: "Save to My Learning" })
    fireEvent.click(saveButton)

    await waitFor(() => expect(saveLearningItem).toHaveBeenCalledWith("docker"))
    expect(await within(panel).findByText("Saved to My Learning")).toBeTruthy()
    expect(await within(panel).findByText(/Saved "docker" to My Learning/)).toBeTruthy()
  })
})
