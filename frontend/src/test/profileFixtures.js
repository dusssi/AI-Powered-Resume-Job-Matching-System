// Test-only examples using the real ProfileOut, /profile/options and
// /resumes/my response shapes. No fixture is imported by production code.
export const options = {
  domains: ["technology", "design"],
  work_modes: ["remote", "hybrid", "onsite"],
  experience_levels: ["entry", "mid"],
  employment_types: ["full_time", "internship"],
  skill_categories: ["technical", "soft", "domain"],
  skill_proficiencies: ["beginner", "intermediate", "advanced"],
  language_proficiencies: ["basic", "conversational", "professional", "fluent", "native"],
  limits: {
    max_education: 20, max_experience: 30, max_projects: 30,
    max_certifications: 30, max_leadership: 20, max_languages: 10,
    max_preferred_roles: 10,
    max_preferred_locations: 10, max_project_skills: 30,
    skill_name_max: 80, url_max: 500,
  },
}

export function makeProfile(overrides = {}) {
  return {
    id: 1, user_id: 1, headline: null, professional_summary: null,
    current_city: null, current_state: null, current_country: null,
    phone: null, linkedin_url: null, portfolio_url: null, github_url: null,
    experience_level: null, total_experience_years: null,
    career_goals: null, preferred_domains: [], preferred_roles: [],
    preferred_locations: [], preferred_work_modes: [], open_to_relocation: false,
    education: [], experience: [], projects: [], certifications: [], skills: [],
    leadership: [], languages: [],
    completeness: { percent: 0, missing_sections: ["basics", "preferences", "skills"] },
    created_at: "2026-10-17T00:00:00Z", updated_at: "2026-10-17T00:00:00Z",
    ...overrides,
  }
}
