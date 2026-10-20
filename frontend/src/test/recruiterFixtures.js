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
    headline: "Backend engineer",
    current_city: "Pune",
    current_state: "Maharashtra",
    current_country: "India",
    experience_level: "mid",
    total_experience_years: 4.5,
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
    headline: "Backend engineer",
    professional_summary: "I build reliable Python services.",
    current_city: "Pune",
    current_state: "Maharashtra",
    current_country: "India",
    phone: "+91 90000 00000",
    linkedin_url: "https://linkedin.com/in/aarav",
    portfolio_url: null,
    github_url: "https://github.com/aarav",
    experience_level: "mid",
    total_experience_years: 4.5,
    skills: ["Python", "FastAPI", "PostgreSQL"],
    education: [{
      id: 41,
      institution: "North University",
      degree: "B.Tech",
      field_of_study: "Computer Science",
      start_date: "2016-08-01",
      end_date: "2020-05-01",
      is_ongoing: false,
      grade: "8.4",
      description: null,
      sort_order: 0,
    }],
    experience: [{
      id: 51,
      employment_type: "full_time",
      company: "Acme",
      title: "Backend Engineer",
      location: "Pune",
      work_mode: "hybrid",
      start_date: "2021-07-01",
      end_date: null,
      is_current: true,
      description: "Built FastAPI services.",
      sort_order: 0,
    }],
    projects: [{
      id: 61,
      name: "Search Tool",
      role: "Lead",
      description: "A semantic search tool.",
      url: "https://example.test/search",
      start_date: "2022-01-01",
      end_date: "2022-03-01",
      skills: ["Python"],
      sort_order: 0,
    }],
    certifications: [{
      id: 71,
      name: "Cloud Certified",
      issuing_organization: "Acme Cloud",
      issue_date: "2023-01-01",
      expiry_date: null,
      credential_id: "ABC-1",
      credential_url: "https://example.test/credential",
    }],
    resumes: [{
      resume_id: 21,
      filename: "aarav-sharma-resume.pdf",
      skills: ["Python", "FastAPI"],
      extracted_characters: 1200,
      uploaded_at: "2026-09-01T09:00:00Z",
    }],
    ...overrides,
  }
}
