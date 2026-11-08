import { Link } from "react-router-dom"

import Badge from "../ui/Badge"
import Card from "../ui/Card"
import {
  candidateLocation,
  experienceLevelLabel,
  formatExperienceYears,
} from "../../utils/recruiter"

const VISIBLE_SKILLS = 10

export default function CandidateDirectoryCard({ candidate, job = null, masked = false }) {
  const name = masked ? "Hidden candidate" : candidate.name
  const location = masked ? "" : candidateLocation(candidate)
  const experience = [
    experienceLevelLabel(candidate.experience_level),
    formatExperienceYears(candidate.total_experience_years),
  ].filter(Boolean)
  const skills = candidate.skills ?? []
  const shown = skills.slice(0, VISIBLE_SKILLS)
  const remaining = skills.length - shown.length
  const candidateIdentifier = candidate.candidate_ref ?? candidate.user_id
  const profileHref = job
    ? `/recruiter/jobs/${job.id}/candidates/${candidateIdentifier}`
    : null

  return (
    <Card className="flex h-full flex-col p-5">
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="text-base font-semibold text-ink-950">{name}</h3>
          {masked && <Badge tone="info">Blind review mask</Badge>}
        </div>
        <p className="mt-1 text-sm text-ink-600">
          {candidate.headline || "No headline provided"}
        </p>
        <p className="mt-1 text-xs text-ink-500">
          {location || (masked ? "Location hidden during blind review" : "Location not provided")}
          {experience.length > 0 ? ` · ${experience.join(" · ")}` : ""}
        </p>
      </div>

      {skills.length > 0 ? (
        <ul aria-label={masked ? "Candidate skills" : `Skills for ${name}`} className="mt-4 flex flex-wrap gap-1.5">
          {shown.map((skill) => (
            <li key={skill}>
              <Badge tone="neutral">{skill}</Badge>
            </li>
          ))}
          {remaining > 0 && (
            <li>
              <Badge tone="neutral">+{remaining} more</Badge>
            </li>
          )}
        </ul>
      ) : (
        <p className="mt-4 text-xs text-ink-500">No skills found in the submitted resume.</p>
      )}

      <div className="mt-5 flex flex-wrap items-center gap-3 border-t border-ink-100 pt-4">
        <p className="text-xs text-ink-500">
          {candidate.resume_count > 0
            ? `${candidate.resume_count} submitted ${candidate.resume_count === 1 ? "resume" : "resumes"}`
            : "No approved resume submitted"}
        </p>
        {profileHref ? (
          <Link
            to={profileHref}
            aria-label={`View profile for ${name}`}
            className="ml-auto inline-flex items-center justify-center rounded-lg border border-ink-200 bg-white px-3.5 py-2 text-sm font-medium text-ink-900 shadow-sm transition-colors hover:bg-ink-50"
          >
            View profile
          </Link>
        ) : (
          <span className="ml-auto text-xs font-medium text-ink-500">
            Select a job to open profiles
          </span>
        )}
      </div>
    </Card>
  )
}
