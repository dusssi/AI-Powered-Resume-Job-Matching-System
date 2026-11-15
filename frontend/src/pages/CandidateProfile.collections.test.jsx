import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"
import CandidateProfile from "./CandidateProfile"
import * as api from "../services/profileService"
import { makeProfile, options } from "../test/profileFixtures"

vi.mock("../services/profileService", async (importOriginal) => ({
  ...await importOriginal(),
  getProfileOptions: vi.fn(), getProfile: vi.fn(), getProfileResumes: vi.fn(),
  createProfileEntry: vi.fn(), updateProfileEntry: vi.fn(), deleteProfileEntry: vi.fn(),
  getSkillSuggestions: vi.fn(),
}))

const cases = [
  {
    collection: "education", title: "Education", singular: "education entry",
    create: [["Institution", "North University"]],
    created: { id: 11, institution: "North University", degree: null, field_of_study: null,
      start_date: null, end_date: null, is_ongoing: false, grade: null, description: null, sort_order: 0 },
    editLabel: "Degree or qualification", editValue: "M.Tech", editField: "degree",
  },
  {
    collection: "experience", title: "Experience", singular: "experience entry",
    create: [["Employment type", "full_time"], ["Company", "Acme"],
      ["Job title", "Engineer"], ["Start date", "2023-01-01"]],
    created: { id: 11, employment_type: "full_time", company: "Acme", title: "Engineer",
      location: null, work_mode: null, start_date: "2023-01-01", end_date: null,
      is_current: false, description: null, sort_order: 0 },
    editLabel: "What did you do?", editValue: "Built reliable tools", editField: "description",
  },
  {
    collection: "projects", title: "Projects", singular: "project",
    create: [["Project name", "Search Tool"]],
    created: { id: 11, name: "Search Tool", role: null, description: null,
      url: null, start_date: null, end_date: null, skills: [], sort_order: 0 },
    editLabel: "Your role", editValue: "Lead", editField: "role",
  },
  {
    collection: "certifications", title: "Certifications", singular: "certification",
    create: [["Certification name", "Cloud Certified"]],
    created: { id: 11, name: "Cloud Certified", issuing_organization: null,
      issue_date: null, expiry_date: null, credential_id: null, credential_url: null },
    editLabel: "Issuing organization", editValue: "Acme", editField: "issuing_organization",
  },
  {
    collection: "leadership", title: "Leadership", singular: "leadership entry",
    create: [["Role or activity", "Tech Lead"], ["Organization", "Coding Club"]],
    created: { id: 11, title: "Tech Lead", organization: "Coding Club",
      start_date: null, end_date: null, is_current: false, description: null, sort_order: 0 },
    editLabel: "What did you do?", editValue: "Led workshops", editField: "description",
  },
  {
    collection: "languages", title: "Languages", singular: "language",
    create: [["Language", "English"], ["Proficiency", "fluent"]],
    created: { id: 11, language: "English", proficiency: "fluent" },
    editLabel: "Proficiency", editValue: "native", editField: "proficiency",
  },
]

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.setItem("access_token", "test-jwt")
  api.getProfileOptions.mockResolvedValue(options)
  api.getProfileResumes.mockResolvedValue([])
  api.getSkillSuggestions.mockResolvedValue([])
  vi.spyOn(window, "confirm").mockReturnValue(true)
})

describe("profile collection editors", () => {
  it.each(cases)("validates and creates, edits, and deletes $collection using actual CRUD contracts", async (entry) => {
    const { collection, title, singular, created, create, editLabel, editValue, editField } = entry
    api.getProfile.mockResolvedValueOnce(makeProfile())
      .mockResolvedValueOnce(makeProfile({ [collection]: [created] }))
      .mockResolvedValueOnce(makeProfile({ [collection]: [{ ...created, [editField]: editValue }] }))
      .mockResolvedValueOnce(makeProfile())
    api.createProfileEntry.mockResolvedValue({ id: 11 })
    api.updateProfileEntry.mockResolvedValue({ id: 11 })
    api.deleteProfileEntry.mockResolvedValue(null)
    render(<MemoryRouter><CandidateProfile /></MemoryRouter>)

    const section = within(await screen.findByRole("region", { name: title }))
    expect(section.getByText(new RegExp(`No ${title.toLowerCase()} yet`))).toBeTruthy()
    fireEvent.click(section.getByRole("button", { name: new RegExp(`Add ${singular}`) }))
    const form = within(section.getByRole("form", { name: `Add ${singular}` }))
    fireEvent.click(form.getByRole("button", { name: `Save ${singular}` }))
    expect(await form.findByRole("alert")).toBeTruthy()
    expect(api.createProfileEntry).not.toHaveBeenCalled()

    for (const [label, value] of create) {
      fireEvent.change(form.getByLabelText(new RegExp(label)), { target: { value } })
    }
    fireEvent.click(form.getByRole("button", { name: `Save ${singular}` }))
    await waitFor(() => expect(api.createProfileEntry).toHaveBeenCalledWith(collection,
      expect.objectContaining(Object.fromEntries(create.map(([label, value]) => [
        {
          Institution: "institution", "Employment type": "employment_type", Company: "company",
          "Job title": "title", "Start date": "start_date", "Role or activity": "title",
          Organization: "organization", Language: "language", Proficiency: "proficiency",
        }[label] ?? "name", value,
      ])))))
    expect(api.createProfileEntry.mock.calls[0][1]).not.toHaveProperty("id")
    expect(api.createProfileEntry.mock.calls[0][1]).not.toHaveProperty("completeness")

    const itemTitle = collection === "experience" ? "Engineer at Acme"
      : collection === "education" ? "North University"
      : collection === "leadership" ? "Tech Lead · Coding Club"
      : collection === "languages" ? "English" : created.name
    const editButton = await section.findByRole("button", { name: `Edit ${singular}: ${itemTitle}` })
    fireEvent.click(editButton)
    const editForm = within(section.getByRole("form", { name: `Edit ${singular}` }))
    fireEvent.change(editForm.getByLabelText(new RegExp(editLabel)), { target: { value: editValue } })
    fireEvent.click(editForm.getByRole("button", { name: "Save changes" }))
    await waitFor(() => expect(api.updateProfileEntry).toHaveBeenCalledWith(collection, 11,
      { [editField]: editValue }))

    fireEvent.click(await section.findByRole("button", { name: `Delete ${singular}: ${itemTitle}` }))
    await waitFor(() => expect(api.deleteProfileEntry).toHaveBeenCalledWith(collection, 11))
    expect(window.confirm).toHaveBeenCalledWith(expect.stringContaining("cannot be undone"))
    expect(await section.findByText(new RegExp(`No ${title.toLowerCase()} yet`))).toBeTruthy()
  })

  it("handles a stale item 404 without removing or overwriting the visible entry", async () => {
    api.getProfile.mockResolvedValue(makeProfile({ education: [cases[0].created] }))
    api.updateProfileEntry.mockRejectedValueOnce(new api.ProfileApiError(404, "Not found."))
    render(<MemoryRouter><CandidateProfile /></MemoryRouter>)
    const section = within(await screen.findByRole("region", { name: "Education" }))
    fireEvent.click(section.getByRole("button", { name: "Edit education entry: North University" }))
    const form = within(section.getByRole("form", { name: "Edit education entry" }))
    fireEvent.change(form.getByLabelText("Degree or qualification"), { target: { value: "M.Tech" } })
    fireEvent.click(form.getByRole("button", { name: "Save changes" }))
    expect(await screen.findByRole("button", { name: "Reload profile" })).toBeTruthy()
    expect(screen.getByText("Not found.")).toBeTruthy()
    expect(section.getByText("North University")).toBeTruthy()
  })

  it("does not delete an entry when the candidate cancels", async () => {
    api.getProfile.mockResolvedValue(makeProfile({ education: [cases[0].created] }))
    window.confirm.mockReturnValue(false)
    render(<MemoryRouter><CandidateProfile /></MemoryRouter>)
    const section = within(await screen.findByRole("region", { name: "Education" }))
    fireEvent.click(section.getByRole("button", { name: "Delete education entry: North University" }))
    expect(api.deleteProfileEntry).not.toHaveBeenCalled()
    expect(section.getByText("North University")).toBeTruthy()
  })
})
