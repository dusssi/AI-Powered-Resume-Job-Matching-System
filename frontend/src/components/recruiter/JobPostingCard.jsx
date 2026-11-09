import { Link } from "react-router-dom"

import Badge from "../ui/Badge"
import Button from "../ui/Button"
import Card from "../ui/Card"
import {
  employmentTypeLabel,
  formatDate,
  jobLocation,
  workModeLabel,
} from "../../utils/recruiter"

const VISIBLE_SKILLS = 8

export default function JobPostingCard({ job, busy = false, onEdit, onDelete }) {
  const skills = job.required_skills ?? []
  const shown = skills.slice(0, VISIBLE_SKILLS)
  const remaining = skills.length - shown.length
  const location = jobLocation(job)
  const meta = [workModeLabel(job.work_mode), employmentTypeLabel(job.employment_type)]
    .filter(Boolean)

  return (
    <Card className="flex h-full flex-col p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="text-lg font-semibold tracking-tight text-ink-950">
            {job.title}
          </h3>
          <p className="mt-1 text-sm text-ink-600">
            {job.company || "Company not specified"}
            {location ? ` · ${location}` : ""}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone={job.is_active ? "success" : "neutral"}>
            {job.is_active ? "Active" : "Closed"}
          </Badge>
          {job.is_blind && <Badge tone="info">Blind review</Badge>}
        </div>
      </div>

      <p className="mt-4 line-clamp-3 whitespace-pre-line text-sm leading-6 text-ink-700">
        {job.description}
      </p>

      {meta.length > 0 && (
        <p className="mt-3 text-xs font-medium uppercase tracking-wide text-ink-500">
          {meta.join(" · ")}
        </p>
      )}

      {skills.length > 0 ? (
        <ul aria-label={`Required skills for ${job.title}`} className="mt-4 flex flex-wrap gap-1.5">
          {shown.map((skill) => (
            <li key={skill}>
              <Badge tone="brand">{skill}</Badge>
            </li>
          ))}
          {remaining > 0 && (
            <li>
              <Badge tone="neutral">+{remaining} more</Badge>
            </li>
          )}
        </ul>
      ) : (
        <p className="mt-4 text-xs text-ink-500">No required skills listed.</p>
      )}

      {(job.preferred_skills ?? []).length > 0 && (
        <div className="mt-3">
          <p className="text-xs font-semibold text-ink-600">Preferred (optional)</p>
          <ul aria-label={`Preferred skills for ${job.title}`} className="mt-1 flex flex-wrap gap-1.5">
            {job.preferred_skills.map((skill) => <li key={skill}><Badge tone="neutral">{skill}</Badge></li>)}
          </ul>
        </div>
      )}

      <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-ink-100 pt-4">
        <Link
          to={`/recruiter/jobs/${job.id}`}
          className="inline-flex items-center justify-center rounded-lg bg-brand-600 px-3.5 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-brand-700 active:bg-brand-800"
        >
          Manage candidates
        </Link>
        <Button
          variant="secondary"
          size="md"
          onClick={() => onEdit(job)}
          disabled={busy}
          aria-label={`Edit job: ${job.title}`}
        >
          Edit
        </Button>
        <Button
          variant="ghost"
          size="md"
          onClick={() => onDelete(job)}
          disabled={busy}
          aria-label={`Delete job: ${job.title}`}
        >
          Delete
        </Button>
        <p className="ml-auto text-xs text-ink-500">
          {job.created_at ? `Posted ${formatDate(job.created_at)}` : ""}
        </p>
      </div>
    </Card>
  )
}
