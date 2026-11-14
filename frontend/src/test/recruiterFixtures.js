// Test-only examples using the real recruiter API response shapes.
// No fixture is imported by production code.
export function makeJob(overrides = {}) {
  return {
    id: 7,
    recruiter_id: 2,
    title: "Senior Backend Engineer",
    description: "Build Python APIs with FastAPI and PostgreSQL.",
    required_skills: ["Python", "FastAPI", "PostgreSQL"],
    company: "Acme",
    location: "Pune, India",
    work_mode: "hybrid",
    employment_type: "full_time",
    is_blind: false,
    is_active: true,
    created_at: "2026-10-01T09:00:00Z",
    updated_at: "2026-10-02T09:00:00Z",
    ...overrides,
  }
}

export function makeRankedCandidate(overrides = {}) {
  return {
    user_id: 11,
    name: "Aarav Sharma",
    headline: "Backend engineer",
    match_score: 0.87,
    semantic_score: 0.9,
    skill_match: 0.8,
    matched_skills: ["python", "fastapi"],
    missing_skills: ["postgresql"],
    explanation:
      "2 of 3 detected job skills match the candidate's demonstrated skills (python, fastapi). " +
      "The final score combines semantic similarity (70%) and skill compatibility (30%); " +
      "it is decision support for human review, not a hiring recommendation.",
    skills: ["Python", "FastAPI", "SQL"],
    experience_level: "mid",
    total_experience_years: 4.5,
    current_location: "Pune, Maharashtra, India",
    resume_id: 21,
    shortlist_status: null,
    ...overrides,
  }
}

export function makeRanking(candidates = null, overrides = {}) {
  const items = candidates ?? [
    makeRankedCandidate(),
    makeRankedCandidate({
      user_id: 12,
      name: "Diya Patel",
      headline: "Data analyst",
      match_score: 0.52,
      semantic_score: 0.6,
      skill_match: 0.33,
      matched_skills: ["python"],
      missing_skills: ["fastapi", "postgresql"],
      skills: ["Python", "SQL"],
      experience_level: "junior",
      total_experience_years: 2,
      current_location: "Mumbai, India",
      resume_id: 22,
      shortlist_status: "reviewed",
      explanation: "1 of 3 detected job skills match the candidate's demonstrated skills (python).",
    }),
  ]

  return {
    job_id: 7,
    job_title: "Senior Backend Engineer",
    is_blind: false,
    candidate_count: items.length,
    candidates: items,
    ...overrides,
  }
}

export function makeCandidateSummary(overrides = {}) {
  return {
    user_id: 11,
    name: "Aarav Sharma",
    headline: null,
    current_city: null,
    current_state: null,
    current_country: null,
    experience_level: null,
    total_experience_years: null,
    skills: ["Python", "FastAPI", "PostgreSQL"],
    resume_count: 1,
    latest_resume_id: 21,
    ...overrides,
  }
}

export function makeShortlistEntry(overrides = {}) {
  return {
    id: 31,
    job_posting_id: 7,
    candidate_user_id: 11,
    candidate_name: "Aarav Sharma",
    status: "new",
    note: null,
    created_at: "2026-10-10T09:00:00Z",
    updated_at: "2026-10-10T09:00:00Z",
    ...overrides,
  }
}

export function makeCandidateDetail(overrides = {}) {
  return {
    user_id: 11,
    name: "Aarav Sharma",
    skills: ["Python", "FastAPI", "PostgreSQL"],
    submitted_resume: {
      variant_name: "Backend Engineer",
      version_number: 2,
      content: {
        sections: [
          {
            heading: "Professional summary",
            items: [{ text: "I build reliable Python services." }],
          },
          {
            heading: "Experience",
            items: [{ text: "Built FastAPI services." }],
          },
        ],
      },
    },
    ...overrides,
  }
}
