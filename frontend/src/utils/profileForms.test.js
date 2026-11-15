import { describe, expect, it } from "vitest"
import {
  basicsFormFromProfile, basicsPayload, collectionFormFromItem, collectionPatch,
  collectionPayload, preferencesFormFromProfile, preferencesPayload,
  validateBasics, validateCollection, validatePreferences,
} from "./profileForms"

const options = { limits: {
  max_preferred_roles: 10, max_preferred_locations: 10,
  max_project_skills: 30, skill_name_max: 80,
} }

describe("strict backend profile payloads", () => {
  it("replaces every basics field and never sends response-only properties", () => {
    const original = { id: 4, completeness: { percent: 25 }, skills: [{ name: "SQL" }],
      headline: "Engineer", current_city: "Pune", total_experience_years: 2.5 }
    const form = basicsFormFromProfile(original)
    form.headline = "  Senior Engineer  "
    form.current_city = ""
    form.total_experience_years = "0"
    const body = basicsPayload(form)

    expect(body).toMatchObject({ headline: "Senior Engineer", current_city: null,
      total_experience_years: 0, professional_summary: null, experience_level: null })
    expect(Object.keys(body)).toHaveLength(11)
    expect(body).not.toHaveProperty("id")
    expect(body).not.toHaveProperty("completeness")
    expect(body).not.toHaveProperty("skills")
    expect(validateBasics(body)).toEqual({})
  })

  it("validates URL, phone, and years without inventing defaults", () => {
    const body = basicsPayload(basicsFormFromProfile(null))
    body.linkedin_url = "javascript:alert(1)"
    body.phone = "123"
    body.total_experience_years = 61
    expect(validateBasics(body)).toMatchObject({
      linkedin_url: expect.stringMatching(/http/),
      phone: expect.stringMatching(/7/),
      total_experience_years: expect.stringMatching(/60/),
    })
    expect(basicsPayload(basicsFormFromProfile(null)).total_experience_years).toBeNull()
  })

  it("sends all preference keys, including cleared lists and structured locations", () => {
    const form = preferencesFormFromProfile({
      preferred_roles: ["Developer"], preferred_domains: ["technology"],
      preferred_work_modes: ["remote"],
      preferred_locations: [{ city: "Pune", state: null, country: "India" }],
      open_to_relocation: true, career_goals: "Grow",
    })
    form.preferred_roles = "Engineer\nDesigner"
    form.preferred_locations.push({ city: "", state: "", country: "UK" })
    form.preferred_domains = []
    const body = preferencesPayload(form)

    expect(body).toEqual({
      preferred_domains: [], preferred_roles: ["Engineer", "Designer"],
      preferred_locations: [
        { city: "Pune", state: null, country: "India" },
        { city: null, state: null, country: "UK" },
      ],
      preferred_work_modes: ["remote"], open_to_relocation: true,
      career_goals: "Grow",
    })
    expect(validatePreferences(body, options)).toEqual({})
  })

  it("rejects a blank preferred location and over-limit roles", () => {
    const body = preferencesPayload({
      ...preferencesFormFromProfile(null),
      preferred_locations: [{ city: "", state: "", country: "" }],
      preferred_roles: Array.from({ length: 11 }, (_, index) => `Role ${index}`).join("\n"),
    })
    expect(validatePreferences(body, options)).toHaveProperty("preferred_locations")
    expect(validatePreferences(body, options)).toHaveProperty("preferred_roles")
  })

  it("creates education with null optional fields and PATCHes only changed fields", () => {
    const item = { id: 9, institution: "University", degree: "B.Tech",
      field_of_study: null, start_date: "2020-08-01", end_date: null,
      is_ongoing: false, grade: null, description: null, sort_order: 0 }
    const form = collectionFormFromItem("education", item)
    form.degree = "M.Tech"
    const body = collectionPayload("education", form)

    expect(body).not.toHaveProperty("id")
    expect(body.field_of_study).toBeNull()
    expect(collectionPatch("education", body, item)).toEqual({ degree: "M.Tech" })
    expect(validateCollection("education", body, options)).toEqual({})
  })

  it("clears a current job's end date and keeps a real employment type", () => {
    const item = { id: 7, company: "Acme", title: "Engineer", employment_type: "full_time",
      location: null, work_mode: "remote", start_date: "2022-01-01",
      end_date: "2024-01-01", is_current: false, description: null, sort_order: 0 }
    const form = collectionFormFromItem("experience", item)
    form.is_current = true
    const body = collectionPayload("experience", form)
    expect(body.end_date).toBeNull()
    expect(body.employment_type).toBe("full_time")
    expect(collectionPatch("experience", body, item)).toEqual({ end_date: null, is_current: true })
  })

  it("parses project skills into an array and checks dates, URLs, and caps", () => {
    const form = collectionFormFromItem("projects")
    form.name = "Search"
    form.skills = "Python, SQL\nDocker"
    form.url = "https://example.test/project"
    form.start_date = "2025-01-01"
    form.end_date = "2024-01-01"
    const body = collectionPayload("projects", form)
    expect(body.skills).toEqual(["Python", "SQL", "Docker"])
    expect(validateCollection("projects", body, options)).toHaveProperty("end_date")
    body.end_date = "2025-02-01"
    expect(validateCollection("projects", body, options)).toEqual({})
    body.url = "ftp://example.test/project"
    body.skills = Array.from({ length: 31 }, (_, index) => `Skill ${index}`)
    expect(validateCollection("projects", body, options)).toMatchObject({
      url: expect.any(String), skills: expect.any(String),
    })
  })

  it("builds leadership payloads that clear end_date while current and validate dates", () => {
    const form = collectionFormFromItem("leadership")
    form.title = "Tech Lead"
    form.organization = "Coding Club"
    form.start_date = "2025-02-01"
    form.end_date = "2025-01-01"
    expect(validateCollection("leadership", collectionPayload("leadership", form), options)).toHaveProperty("end_date")
    form.end_date = ""
    form.is_current = true
    const body = collectionPayload("leadership", form)
    expect(body.end_date).toBeNull()
    expect(validateCollection("leadership", body, options)).toEqual({})
  })

  it("keeps only changed leadership and language fields in a patch", () => {
    const item = {
      id: 4, language: "English", normalized_name: "english", proficiency: "professional",
    }
    const form = collectionFormFromItem("languages", item)
    expect(collectionPatch("languages", collectionPayload("languages", form), item)).toEqual({})
    form.proficiency = "fluent"
    const body = collectionPayload("languages", form)
    expect(collectionPatch("languages", body, item)).toEqual({ proficiency: "fluent" })

    const leadership = {
      id: 5, title: "Tech Lead", organization: "Coding Club", start_date: null,
      end_date: null, is_current: true, description: null, sort_order: 0,
    }
    const leadershipForm = collectionFormFromItem("leadership", leadership)
    expect(collectionPatch(
      "leadership", collectionPayload("leadership", leadershipForm), leadership,
    )).toEqual({})
  })

  it("requires language proficiency to be one of the backend values", () => {
    const form = collectionFormFromItem("languages")
    form.language = "Hindi"
    form.proficiency = ""
    const body = collectionPayload("languages", form)
    expect(validateCollection("languages", body, options)).toHaveProperty("proficiency")
    form.proficiency = "native"
    expect(validateCollection("languages", collectionPayload("languages", form), options)).toEqual({})
  })

  it("validates certification expiry and required fields", () => {
    const form = collectionFormFromItem("certifications")
    form.issue_date = "2026-03-01"
    form.expiry_date = "2025-03-01"
    const body = collectionPayload("certifications", form)
    expect(validateCollection("certifications", body, options)).toMatchObject({
      name: expect.any(String), expiry_date: expect.any(String),
    })
    form.name = "Cloud Practitioner"
    form.expiry_date = "2027-03-01"
    expect(validateCollection("certifications", collectionPayload("certifications", form), options)).toEqual({})
  })
})
