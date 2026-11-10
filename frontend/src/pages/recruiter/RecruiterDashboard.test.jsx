import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"

import RecruiterDashboard from "./RecruiterDashboard"
import * as recruiter from "../../services/recruiterService"
import { makeJob } from "../../test/recruiterFixtures"

vi.mock("../../services/recruiterService", async (importOriginal) => ({
  ...await importOriginal(),
  listJobPostings: vi.fn(),
  getRecruiterAnalytics: vi.fn(),
  getRecruiterActivity: vi.fn(),
  createJobPosting: vi.fn(),
  updateJobPosting: vi.fn(),
  deleteJobPosting: vi.fn(),
}))

function renderDashboard() {
  return render(
    <MemoryRouter initialEntries={["/recruiter"]}>
      <RecruiterDashboard />
    </MemoryRouter>,
  )
}

beforeEach(() => {
  vi.resetAllMocks()
  recruiter.listJobPostings.mockResolvedValue([makeJob()])
  recruiter.getRecruiterActivity.mockResolvedValue([])
  recruiter.getRecruiterAnalytics.mockResolvedValue({
    generated_at: "2026-11-08T00:00:00Z",
    jobs: { total: 1, active: 1 },
    applications: { total: 3, by_status: { applied: 2, interview: 1 } },
    shortlist: { total: 1, by_status: { shortlisted: 1 } },
    definitions: {
      applications: "Persisted eligible applications.",
      shortlist: "Persisted shortlist records.",
      jobs: "Postings owned by the recruiter.",
    },
  })
  vi.spyOn(window, "confirm").mockReturnValue(true)
})

describe("Recruiter dashboard", () => {
  it("lists owned postings and displays server-computed operational metrics", async () => {
    recruiter.listJobPostings.mockResolvedValue([
      makeJob(),
      makeJob({
        id: 8,
        title: "Data Analyst",
        required_skills: ["SQL"],
        preferred_skills: ["Kubernetes"],
        work_mode: "remote",
        employment_type: "contract",
        is_blind: true,
        is_active: false,
      }),
    ])

    renderDashboard()

    expect(await screen.findByText("Senior Backend Engineer")).toBeTruthy()
    expect(screen.getByText("Data Analyst")).toBeTruthy()
    expect(screen.getByText("Preferred (optional)")).toBeTruthy()
    expect(screen.getByText("Kubernetes")).toBeTruthy()
    expect(screen.getByText(/2 postings · 1 active · 1 blind review/)).toBeTruthy()
    expect(screen.getByText("Active")).toBeTruthy()
    expect(screen.getByText("Closed")).toBeTruthy()
    expect(screen.getByText("Blind review")).toBeTruthy()
    expect(screen.getByText(/Hybrid/)).toBeTruthy()
    expect(screen.getByText(/Full-time/)).toBeTruthy()
    expect(recruiter.listJobPostings).toHaveBeenCalledTimes(1)
    expect(await screen.findByText("Eligible applications")).toBeTruthy()
    expect(screen.getByText("Shortlist records")).toBeTruthy()
    expect(screen.getByText("Persisted eligible applications.")).toBeTruthy()
  })

  it("shows recent recruiter activity using only a pseudonymous candidate reference", async () => {
    recruiter.getRecruiterActivity.mockResolvedValue([{
      application_id: 44,
      job_posting_id: 3,
      job_title: "Senior Backend Engineer",
      candidate_reference: "12345678-1234-4234-8234-123456789abc",
      status: "interview",
      activity_at: "2026-11-10T10:00:00Z",
    }])
    renderDashboard()
    expect(await screen.findByText("Application moved to interview")).toBeTruthy()
    expect(screen.getByText(/Candidate reference 12345678/)).toBeTruthy()
    expect(screen.queryByText(/candidate@example/i)).toBeNull()
  })

  it("shows an honest empty state and opens the create form", async () => {
    recruiter.listJobPostings.mockResolvedValue([])
    renderDashboard()

    expect(await screen.findByText("No job postings yet")).toBeTruthy()
    expect(screen.getByText(/Nothing is pre-filled/)).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Create your first job" }))
    expect(screen.getByRole("heading", { name: "New job posting" })).toBeTruthy()
    expect(screen.getByLabelText(/Job title/)).toBeTruthy()
  })

  it("validates required fields locally before calling the API", async () => {
    recruiter.listJobPostings.mockResolvedValue([])
    renderDashboard()
    await screen.findByText("No job postings yet")
    fireEvent.click(screen.getByRole("button", { name: "Create your first job" }))

    fireEvent.click(screen.getByRole("button", { name: "Publish job" }))
    expect(await screen.findByText("Enter a job title.")).toBeTruthy()
    expect(recruiter.createJobPosting).not.toHaveBeenCalled()

    fireEvent.change(screen.getByLabelText(/Job title/), { target: { value: "Backend Engineer" } })
    fireEvent.click(screen.getByRole("button", { name: "Publish job" }))
    expect(await screen.findByText("Add a job description.")).toBeTruthy()
    expect(recruiter.createJobPosting).not.toHaveBeenCalled()
  })

  it("creates a blind posting from the documented payload and prepends it", async () => {
    recruiter.listJobPostings.mockResolvedValue([])
    recruiter.createJobPosting.mockResolvedValue(makeJob({
      id: 9,
      title: "Staff Engineer",
      required_skills: ["Python", "FastAPI", "Docker"],
      preferred_skills: [],
      company: null,
      work_mode: "remote",
      employment_type: null,
      is_blind: true,
    }))
    renderDashboard()
    await screen.findByText("No job postings yet")
    fireEvent.click(screen.getByRole("button", { name: "Create your first job" }))

    fireEvent.change(screen.getByLabelText(/Job title/), { target: { value: "  Staff Engineer  " } })
    fireEvent.change(screen.getByLabelText(/Job description/), {
      target: { value: "Own the platform APIs." },
    })
    fireEvent.change(screen.getByLabelText("Required skills"), {
      target: { value: "Python, FastAPI\nDocker\npython" },
    })
    fireEvent.change(screen.getByLabelText("Preferred skills"), {
      target: { value: "Kubernetes, Terraform" },
    })
    fireEvent.change(screen.getByLabelText("Work mode"), { target: { value: "remote" } })
    fireEvent.click(screen.getByRole("checkbox", { name: /Blind hiring/ }))
    fireEvent.click(screen.getByRole("button", { name: "Publish job" }))

    await waitFor(() => expect(recruiter.createJobPosting).toHaveBeenCalledWith({
      title: "Staff Engineer",
      description: "Own the platform APIs.",
      required_skills: ["Python", "FastAPI", "Docker"],
      preferred_skills: ["Kubernetes", "Terraform"],
      company: null,
      location: null,
      work_mode: "remote",
      employment_type: null,
      is_blind: true,
      is_active: true,
    }))
    expect(await screen.findByText("Job posting published.")).toBeTruthy()
    expect(await screen.findByText("Staff Engineer")).toBeTruthy()
    expect(screen.getByText("Blind review")).toBeTruthy()
  })

  it("edits an existing posting through PATCH and replaces the card", async () => {
    const job = makeJob()
    recruiter.listJobPostings.mockResolvedValue([job])
    recruiter.updateJobPosting.mockResolvedValue(makeJob({
      title: "Principal Backend Engineer",
      required_skills: ["Python", "FastAPI", "PostgreSQL", "Kubernetes"],
      preferred_skills: [],
    }))
    renderDashboard()

    fireEvent.click(await screen.findByRole("button", {
      name: "Edit job: Senior Backend Engineer",
    }))
    expect(screen.getByLabelText(/Job title/).value).toBe("Senior Backend Engineer")
    fireEvent.change(screen.getByLabelText(/Job title/), {
      target: { value: "Principal Backend Engineer" },
    })
    fireEvent.change(screen.getByLabelText("Required skills"), {
      target: { value: "Python, FastAPI, PostgreSQL, Kubernetes" },
    })
    fireEvent.click(screen.getByRole("button", { name: "Save changes" }))

    await waitFor(() => expect(recruiter.updateJobPosting).toHaveBeenCalledWith(7, {
      title: "Principal Backend Engineer",
      description: "Build Python APIs with FastAPI and PostgreSQL.",
      required_skills: ["Python", "FastAPI", "PostgreSQL", "Kubernetes"],
      preferred_skills: [],
      company: "Acme",
      location: "Pune, India",
      work_mode: "hybrid",
      employment_type: "full_time",
      is_blind: false,
      is_active: true,
    }))
    expect(await screen.findByText("Job posting updated.")).toBeTruthy()
    expect(await screen.findByRole("heading", { name: "Principal Backend Engineer" })).toBeTruthy()
    expect(screen.queryByRole("heading", { name: "Senior Backend Engineer" })).toBeNull()
  })

  it("keeps the form open and shows the server message when saving fails", async () => {
    recruiter.listJobPostings.mockResolvedValue([])
    recruiter.createJobPosting.mockRejectedValueOnce(
      new recruiter.RecruiterApiError(422, "title: String should have at least 1 character"),
    )
    renderDashboard()
    await screen.findByText("No job postings yet")
    fireEvent.click(screen.getByRole("button", { name: "Create your first job" }))
    fireEvent.change(screen.getByLabelText(/Job title/), { target: { value: "Backend Engineer" } })
    fireEvent.change(screen.getByLabelText(/Job description/), { target: { value: "Build APIs" } })
    fireEvent.click(screen.getByRole("button", { name: "Publish job" }))

    expect(await screen.findByText("title: String should have at least 1 character")).toBeTruthy()
    expect(screen.getByRole("heading", { name: "New job posting" })).toBeTruthy()
    expect(screen.queryByText("Job posting published.")).toBeNull()
  })

  it("deletes only after confirmation and removes the card", async () => {
    recruiter.listJobPostings.mockResolvedValue([makeJob()])
    recruiter.deleteJobPosting.mockResolvedValue(null)
    renderDashboard()

    fireEvent.click(await screen.findByRole("button", {
      name: "Delete job: Senior Backend Engineer",
    }))

    await waitFor(() => expect(recruiter.deleteJobPosting).toHaveBeenCalledWith(7))
    expect(window.confirm).toHaveBeenCalledTimes(1)
    expect(await screen.findByText("No job postings yet")).toBeTruthy()
    expect(screen.queryByText("Senior Backend Engineer")).toBeNull()
  })

  it("does not call the API when deletion is cancelled", async () => {
    window.confirm.mockReturnValue(false)
    renderDashboard()
    await screen.findByText("Senior Backend Engineer")

    fireEvent.click(screen.getByRole("button", { name: "Delete job: Senior Backend Engineer" }))
    expect(recruiter.deleteJobPosting).not.toHaveBeenCalled()
    expect(screen.getByText("Senior Backend Engineer")).toBeTruthy()
  })

  it("keeps the card and reports a failed delete", async () => {
    recruiter.deleteJobPosting.mockRejectedValueOnce(
      new recruiter.RecruiterApiError(500, "Unable to delete while shortlists exist."),
    )
    renderDashboard()
    await screen.findByText("Senior Backend Engineer")

    fireEvent.click(screen.getByRole("button", { name: "Delete job: Senior Backend Engineer" }))

    expect(await screen.findByText("Unable to delete while shortlists exist.")).toBeTruthy()
    expect(screen.getByText("Senior Backend Engineer")).toBeTruthy()
  })

  it("shows a retryable load error and recovers", async () => {
    recruiter.listJobPostings
      .mockRejectedValueOnce(new recruiter.RecruiterApiError(500, "The server failed."))
      .mockResolvedValueOnce([makeJob()])
    renderDashboard()

    expect(await screen.findByText("We couldn't load your job postings.")).toBeTruthy()
    expect(screen.getByText("The server failed.")).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))

    expect(await screen.findByText("Senior Backend Engineer")).toBeTruthy()
    expect(recruiter.listJobPostings).toHaveBeenCalledTimes(2)
  })
})


  it("shows an analytics error without inventing metrics and supports retry", async () => {
    recruiter.getRecruiterAnalytics
      .mockRejectedValueOnce(new recruiter.RecruiterApiError(503, "Analytics unavailable."))
      .mockResolvedValueOnce({
        generated_at: "2026-11-08T00:00:00Z",
        jobs: { total: 1, active: 1 },
        applications: { total: 0, by_status: {} },
        shortlist: { total: 0, by_status: {} },
        definitions: {
          applications: "Persisted eligible applications.",
          shortlist: "Persisted shortlist records.",
          jobs: "Postings owned by the recruiter.",
        },
      })

    renderDashboard()
    expect(await screen.findByText("Analytics unavailable.")).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Retry analytics" }))
    expect(await screen.findByText("Eligible applications")).toBeTruthy()
    expect(recruiter.getRecruiterAnalytics).toHaveBeenCalledTimes(2)
  })
