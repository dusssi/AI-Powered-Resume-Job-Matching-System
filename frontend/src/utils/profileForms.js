// These fields mirror backend/app/schemas/profile.py. Build request bodies
// explicitly: response-only keys (id, source, completeness, timestamps) must
// never be sent back to the strict Pydantic input models.
export const basicsFields = [
  { name: "headline", label: "Professional headline", maxLength: 150, placeholder: "e.g. Product designer building useful tools" },
  { name: "professional_summary", label: "About you", type: "textarea", maxLength: 2000, rows: 4, placeholder: "What do you do best, and what comes next?" },
  { name: "current_city", label: "City", maxLength: 100 },
  { name: "current_state", label: "State or region", maxLength: 100 },
  { name: "current_country", label: "Country", maxLength: 100 },
  { name: "phone", label: "Phone", type: "tel", maxLength: 30, placeholder: "+91 98765 43210" },
  { name: "linkedin_url", label: "LinkedIn URL", type: "url", maxLength: 500 },
  { name: "portfolio_url", label: "Portfolio URL", type: "url", maxLength: 500 },
  { name: "github_url", label: "GitHub URL", type: "url", maxLength: 500 },
  { name: "experience_level", label: "Experience level", type: "select", choices: "experience_levels" },
  { name: "total_experience_years", label: "Years of experience", type: "number", min: 0, max: 60, step: 0.1 },
]

export const collectionDefinitions = {
  education: {
    title: "Education", singular: "education entry", limitKey: "max_education",
    description: "Add your qualifications, from a degree to current studies.",
    fields: [
      { name: "institution", label: "Institution", required: true, maxLength: 200 },
      { name: "degree", label: "Degree or qualification", maxLength: 150 },
      { name: "field_of_study", label: "Field of study", maxLength: 150 },
      { name: "start_date", label: "Start date", type: "date" },
      { name: "end_date", label: "End or expected date", type: "date" },
      { name: "is_ongoing", label: "I am currently studying here", type: "checkbox" },
      { name: "grade", label: "Grade", maxLength: 50 },
      { name: "description", label: "Details", type: "textarea", maxLength: 2000, rows: 3 },
      { name: "sort_order", label: "Display order", type: "number", min: 0, max: 10000, step: 1 },
    ],
  },
  experience: {
    title: "Experience", singular: "experience entry", limitKey: "max_experience",
    description: "Show the work and internships that have shaped your career.",
    fields: [
      { name: "employment_type", label: "Employment type", type: "select", choices: "employment_types", required: true },
      { name: "company", label: "Company", required: true, maxLength: 200 },
      { name: "title", label: "Job title", required: true, maxLength: 200 },
      { name: "location", label: "Location", maxLength: 200 },
      { name: "work_mode", label: "Work mode", type: "select", choices: "work_modes" },
      { name: "start_date", label: "Start date", type: "date", required: true },
      { name: "end_date", label: "End date", type: "date" },
      { name: "is_current", label: "I currently work here", type: "checkbox" },
      { name: "description", label: "What did you do?", type: "textarea", maxLength: 3000, rows: 3 },
      { name: "sort_order", label: "Display order", type: "number", min: 0, max: 10000, step: 1 },
    ],
  },
  projects: {
    title: "Projects", singular: "project", limitKey: "max_projects",
    description: "Share the things you have made or contributed to.",
    fields: [
      { name: "name", label: "Project name", required: true, maxLength: 200 },
      { name: "role", label: "Your role", maxLength: 150 },
      { name: "description", label: "Project details", type: "textarea", maxLength: 3000, rows: 3 },
      { name: "url", label: "Project URL", type: "url", maxLength: 500 },
      { name: "start_date", label: "Start date", type: "date" },
      { name: "end_date", label: "End date", type: "date" },
      { name: "skills", label: "Skills used", type: "tags", rows: 2, hint: "Separate skills with a comma or a new line." },
      { name: "sort_order", label: "Display order", type: "number", min: 0, max: 10000, step: 1 },
    ],
  },
  certifications: {
    title: "Certifications", singular: "certification", limitKey: "max_certifications",
    description: "Make your credentials easy to find and verify.",
    fields: [
      { name: "name", label: "Certification name", required: true, maxLength: 200 },
      { name: "issuing_organization", label: "Issuing organization", maxLength: 200 },
      { name: "issue_date", label: "Issue date", type: "date" },
      { name: "expiry_date", label: "Expiry date", type: "date" },
      { name: "credential_id", label: "Credential ID", maxLength: 100 },
      { name: "credential_url", label: "Credential URL", type: "url", maxLength: 500 },
    ],
  },
  leadership: {
    title: "Leadership", singular: "leadership entry", limitKey: "max_leadership",
    description: "Clubs, teams, volunteering, mentoring — anywhere you led.",
    fields: [
      { name: "title", label: "Role or activity", required: true, maxLength: 200 },
      { name: "organization", label: "Organization", maxLength: 200 },
      { name: "start_date", label: "Start date", type: "date" },
      { name: "end_date", label: "End date", type: "date" },
      { name: "is_current", label: "I currently hold this role", type: "checkbox" },
      { name: "description", label: "What did you do?", type: "textarea", maxLength: 2000, rows: 3 },
      { name: "sort_order", label: "Display order", type: "number", min: 0, max: 10000, step: 1 },
    ],
  },
  languages: {
    title: "Languages", singular: "language", limitKey: "max_languages",
    description: "The languages you work in, with your honest proficiency.",
    fields: [
      { name: "language", label: "Language", required: true, maxLength: 80 },
      { name: "proficiency", label: "Proficiency", type: "select", choices: "language_proficiencies", required: true },
    ],
  },
}

export function displayOption(value) {
  if (value === "hr") return "HR"
  return String(value).replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase())
}

const optional = (value) => String(value ?? "").trim() || null

export function issuesToFieldErrors(issues = []) {
  const errors = {}
  for (const { loc, msg } of issues) {
    const field = Array.isArray(loc) ? loc[1] : null
    if (typeof field === "string") errors[field] = msg
  }
  return errors
}

export function splitEntries(text, delimiter = /\r?\n/) {
  return String(text ?? "").split(delimiter).map((item) => item.trim()).filter(Boolean)
}

function isWebUrl(value) {
  if (!value) return true
  try {
    const url = new URL(value)
    return (url.protocol === "http:" || url.protocol === "https:") && Boolean(url.hostname)
  } catch {
    return false
  }
}

export function basicsFormFromProfile(profile) {
  return Object.fromEntries(basicsFields.map(({ name }) => [
    name, profile?.[name] == null ? "" : String(profile[name]),
  ]))
}

export function basicsPayload(form) {
  return Object.fromEntries(basicsFields.map(({ name }) => {
    if (name === "total_experience_years") {
      return [name, String(form[name] ?? "").trim() === "" ? null : Number(form[name])]
    }
    return [name, optional(form[name])]
  }))
}

export function validateBasics(body) {
  const errors = {}
  for (const { name, label, maxLength, type } of basicsFields) {
    const value = body[name]
    if (maxLength && value && value.length > maxLength) {
      errors[name] = `${label} must be at most ${maxLength} characters.`
    }
    if (type === "url" && !isWebUrl(value)) {
      errors[name] = "Use a complete http:// or https:// URL."
    }
  }
  const years = body.total_experience_years
  if (years !== null && (!Number.isFinite(years) || years < 0 || years > 60)) {
    errors.total_experience_years = "Enter a number between 0 and 60."
  }
  if (body.phone) {
    const digits = body.phone.split(/\s*(?:x|ext\.?)\s*/i)[0].replace(/\D/g, "")
    if (!/^\+?[\d\s().-]+(?:\s*(?:x|ext\.?)\s*\d{1,6})?$/i.test(body.phone)
        || digits.length < 7 || digits.length > 15) {
      errors.phone = "Enter a phone number with 7–15 digits."
    }
  }
  return errors
}

export function preferencesFormFromProfile(profile) {
  return {
    preferred_domains: [...(profile?.preferred_domains ?? [])],
    preferred_roles: (profile?.preferred_roles ?? []).join("\n"),
    preferred_locations: (profile?.preferred_locations ?? []).map((location) => ({
      city: location.city ?? "", state: location.state ?? "", country: location.country ?? "",
    })),
    preferred_work_modes: [...(profile?.preferred_work_modes ?? [])],
    open_to_relocation: profile?.open_to_relocation ?? false,
    career_goals: profile?.career_goals ?? "",
  }
}

export function preferencesPayload(form) {
  return {
    preferred_domains: [...form.preferred_domains],
    preferred_roles: splitEntries(form.preferred_roles),
    preferred_locations: form.preferred_locations.map(({ city, state, country }) => ({
      city: optional(city), state: optional(state), country: optional(country),
    })),
    preferred_work_modes: [...form.preferred_work_modes],
    open_to_relocation: Boolean(form.open_to_relocation),
    career_goals: optional(form.career_goals),
  }
}

export function validatePreferences(body, options) {
  const errors = {}
  if (body.preferred_roles.length > options.limits.max_preferred_roles
      || body.preferred_roles.some((role) => role.length > 80)) {
    errors.preferred_roles = `Add at most ${options.limits.max_preferred_roles} roles (80 characters each).`
  }
  if (body.preferred_locations.length > options.limits.max_preferred_locations) {
    errors.preferred_locations = `Add at most ${options.limits.max_preferred_locations} locations.`
  } else if (body.preferred_locations.some((location) =>
    (!location.city && !location.state && !location.country)
      || Object.values(location).some((part) => part && part.length > 100))) {
    errors.preferred_locations = "Each location needs a city, state, or country (up to 100 characters each)."
  }
  if (body.career_goals && body.career_goals.length > 1500) {
    errors.career_goals = "Career goals must be at most 1500 characters."
  }
  return errors
}

function definitionFor(collection) {
  const definition = collectionDefinitions[collection]
  if (!definition) throw new Error("Unknown profile collection.")
  return definition
}

export function collectionFormFromItem(collection, item) {
  const { fields } = definitionFor(collection)
  return Object.fromEntries(fields.map(({ name, type }) => {
    const value = item?.[name]
    if (type === "checkbox") return [name, Boolean(value)]
    if (type === "tags") return [name, (value ?? []).join(", ")]
    if (type === "number") return [name, String(value ?? 0)]
    return [name, value ?? ""]
  }))
}

export function collectionPayload(collection, form) {
  const { fields } = definitionFor(collection)
  const body = Object.fromEntries(fields.map(({ name, type, required }) => {
    const value = form[name]
    if (type === "checkbox") return [name, Boolean(value)]
    if (type === "tags") return [name, splitEntries(value, /[,\r\n]+/)]
    if (type === "number") return [name, String(value ?? "").trim() === "" ? NaN : Number(value)]
    if (required) return [name, String(value ?? "").trim()]
    return [name, optional(value)]
  }))
  if ((collection === "experience" || collection === "leadership") && body.is_current) body.end_date = null
  return body
}

export function collectionPatch(collection, body, originalItem) {
  const original = collectionPayload(collection, collectionFormFromItem(collection, originalItem))
  return Object.fromEntries(Object.entries(body).filter(([key, value]) =>
    JSON.stringify(value) !== JSON.stringify(original[key])))
}

export function validateCollection(collection, body, options) {
  const { fields } = definitionFor(collection)
  const errors = {}

  for (const { name, label, type, required, maxLength } of fields) {
    const value = body[name]
    if (required && (value === "" || value === null)) {
      errors[name] = `${label} is required.`
    } else if (maxLength && value && value.length > maxLength) {
      errors[name] = `${label} must be at most ${maxLength} characters.`
    } else if (type === "url" && !isWebUrl(value)) {
      errors[name] = "Use a complete http:// or https:// URL."
    } else if (type === "number" && (!Number.isInteger(value) || value < 0 || value > 10000)) {
      errors[name] = "Enter a whole number between 0 and 10000."
    }
  }

  const start = body.start_date ?? body.issue_date
  const end = body.end_date ?? body.expiry_date
  const endField = collection === "certifications" ? "expiry_date" : "end_date"
  if (start && end && end < start) {
    errors[endField] = "The end date cannot be before the start date."
  }
  if (collection === "projects") {
    if (body.skills.length > options.limits.max_project_skills
        || body.skills.some((skill) => skill.length > options.limits.skill_name_max)) {
      errors.skills = `Add at most ${options.limits.max_project_skills} skills (${options.limits.skill_name_max} characters each).`
    }
  }
  return errors
}
