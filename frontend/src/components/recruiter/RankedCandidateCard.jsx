import { Link } from "react-router-dom"

import Badge from "../ui/Badge"
import Button from "../ui/Button"
import Card from "../ui/Card"
import {
  experienceLevelLabel,
  formatExperienceYears,
  percentValue,
  shortlistStatusLabel,
  shortlistStatusTone,
} from "../../utils/recruiter"
import { formatScore } from "../../utils/scores"

function ScoreBar({ label, weight, value }) {
  const percent = percentValue(value)

  return (
    <div>
      <div className="flex items-baseline justify-between gap-2">
        <p className="text-xs font-medium text-ink-700">
          {label}
          <span className="ml-1 font-normal text-ink-500">({weight} weight)</span>
        </p>
        <p className="text-xs font-semibold text-ink-900">{formatScore(value)}</p>
      </div>
      <div
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percent ?? 0}
        className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-ink-100"
      >
        <div
          className="h-1.5 rounded-full bg-brand-600"
          style={{ width: `${percent ?? 0}%` }}
        />
      </div>
    </div>
  )
}

/**
 * One row from GET /recruiter/jobs/{id}/candidates.
 *
 * The rank, hybrid score, components, matched/missing skills and
 * explanation are displayed exactly as the server returned them. The
 * card never recalculates a score or claims a hiring probability.
 */
export default function RankedCandidateCard({
  candidate,
  rank,
  blind = false,
  jobId,
  busy = false,
  onAddToShortlist,
}) {
  // The API already masks these fields for a blind posting. Re-apply the
  // job-level rule in the view so a future server regression cannot leak
  // an identity through an otherwise unchanged response.
  const displayName = blind ? "Hidden candidate" : candidate.name
  const location = blind ? null : candidate.current_location
  const experience = [
    experienceLevelLabel(candidate.experience_level),
    formatExperienceYears(candidate.total_experience_years),
  ].filter(Boolean)
  const candidateIdentifier = candidate.candidate_ref ?? candidate.user_id
  const detailHref = `/recruiter/jobs/${jobId}/candidates/${candidateIdentifier}`
  const status = candidate.shortlist_status

  return (
    <Card className="p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex min-w-0 items-start gap-3">
          <span
            aria-label={`Rank ${rank}`}
            className="inline-flex size-9 shrink-0 items-center justify-center rounded-full bg-ink-950 text-sm font-bold text-white"
          >
            {rank}
          </span>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-base font-semibold text-ink-950">{displayName}</h3>
              {blind && <Badge tone="info">Blind review</Badge>}
              {status && (
                <Badge tone={shortlistStatusTone(status)}>
                  {shortlistStatusLabel(status)}
                </Badge>
              )}
            </div>
            <p className="mt-1 text-sm text-ink-600">
              {candidate.headline || "No headline provided"}
            </p>
            <p className="mt-1 text-xs text-ink-500">
              {location || (blind ? "Location hidden during blind review" : "Location not provided")}
              {experience.length > 0 ? ` · ${experience.join(" · ")}` : ""}
            </p>
          </div>
        </div>

        <div className="shrink-0 text-right">
          <p className="text-xs font-medium uppercase tracking-wide text-ink-500">Match score</p>
          <p className="mt-1 text-3xl font-bold tracking-tight text-ink-950">
            {formatScore(candidate.match_score)}
          </p>
          <p className="text-xs text-ink-500">Hybrid 70/30</p>
        </div>
      </div>

      <div className="mt-5 grid gap-4 rounded-xl border border-ink-100 bg-ink-50/50 p-4 sm:grid-cols-2">
        <ScoreBar label="Semantic similarity" weight="70%" value={candidate.semantic_score} />
        <ScoreBar label="Skill compatibility" weight="30%" value={candidate.skill_match} />
      </div>

      <div className="mt-5 grid gap-4 sm:grid-cols-2">
        <div>
          <h4 className="text-xs font-bold uppercase tracking-wide text-emerald-800">
            Matched skills
          </h4>
          {candidate.matched_skills?.length ? (
            <ul className="mt-2 flex flex-wrap gap-1.5">
              {candidate.matched_skills.map((skill) => (
                <li key={skill}><Badge tone="success">{skill}</Badge></li>
              ))}
            </ul>
          ) : (
            <p className="mt-1 text-xs text-ink-500">No required skills matched.</p>
          )}
        </div>
        <div>
          <h4 className="text-xs font-bold uppercase tracking-wide text-amber-800">
            Missing required skills
          </h4>
          {candidate.missing_skills?.length ? (
            <ul className="mt-2 flex flex-wrap gap-1.5">
              {candidate.missing_skills.map((skill) => (
                <li key={skill}><Badge tone="warning">{skill}</Badge></li>
              ))}
            </ul>
          ) : (
            <p className="mt-1 text-xs text-ink-500">No missing job skills detected.</p>
          )}
        </div>
      </div>

      {(candidate.matched_preferred_skills?.length > 0 || candidate.missing_preferred_skills?.length > 0) && (
        <div className="mt-4 rounded-lg bg-ink-50 p-3">
          <h4 className="text-xs font-bold uppercase tracking-wide text-ink-700">Preferred skills · optional</h4>
          <p className="mt-1 text-xs text-ink-600">Preferred skills are informational and do not count as missing required skills or affect the match score.</p>
          {candidate.matched_preferred_skills?.length > 0 && <p className="mt-2 text-xs">Found: {candidate.matched_preferred_skills.join(", ")}</p>}
          {candidate.missing_preferred_skills?.length > 0 && <p className="mt-1 text-xs text-ink-500">Not detected: {candidate.missing_preferred_skills.join(", ")}</p>}
        </div>
      )}

      <div className="mt-5 rounded-xl border border-brand-100 bg-brand-50/60 p-4">
        <h4 className="text-xs font-bold uppercase tracking-wide text-brand-800">
          Why this candidate
        </h4>
        <p className="mt-2 text-sm leading-6 text-ink-800">{candidate.explanation}</p>
      </div>

      <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-ink-100 pt-4">
        <Link
          to={detailHref}
          className="inline-flex items-center justify-center rounded-lg bg-brand-600 px-3.5 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-brand-700"
        >
          View full profile
        </Link>

        {status ? (
          <Link
            to={detailHref}
            className="inline-flex items-center justify-center rounded-lg border border-ink-200 bg-white px-3.5 py-2 text-sm font-medium text-ink-900 shadow-sm transition-colors hover:bg-ink-50"
          >
            Update review
          </Link>
        ) : (
          <Button
            variant="secondary"
            onClick={() => onAddToShortlist(candidate)}
            disabled={busy}
            aria-label={`Add ${displayName} to the shortlist`}
          >
            Add to shortlist
          </Button>
        )}

        <p className="ml-auto text-xs text-ink-500">
          Ranked by the backend; the order is not changed here.
        </p>
      </div>
    </Card>
  )
}
