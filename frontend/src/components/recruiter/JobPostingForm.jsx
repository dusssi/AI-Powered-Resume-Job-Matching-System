import { useState } from "react"

import Button from "../ui/Button"
import Field from "../ui/Field"
import Input from "../ui/Input"
import Select from "../ui/Select"
import Textarea from "../ui/Textarea"
import {
  EMPLOYMENT_TYPE_OPTIONS,
  MAX_JOB_SKILLS,
  MAX_TITLE_LENGTH,
  WORK_MODE_OPTIONS,
  parseSkillsInput,
} from "../../utils/recruiter"

const EMPTY_FORM = {
  title: "",
  description: "",
  skills: "",
  company: "",
  location: "",
  workMode: "",
  employmentType: "",
  companyLogoUrl: "",
  experienceLevel: "",
  experienceYearsMin: "",
  salaryMin: "",
  salaryMax: "",
  salaryCurrency: "USD",
  applicationDeadline: "",
  preferredSkills: "",
  isBlind: false,
  isActive: true,
}

function formFromJob(job) {
  if (!job) return EMPTY_FORM

  return {
    title: job.title ?? "",
    description: job.description ?? "",
    skills: (job.required_skills ?? []).join(", "),
    company: job.company ?? "",
    location: job.location ?? "",
    workMode: job.work_mode ?? "",
    employmentType: job.employment_type ?? "",
    companyLogoUrl: job.details?.company_logo_url ?? "",
    experienceLevel: job.details?.experience_level ?? "",
    experienceYearsMin: job.details?.experience_years_min ?? "",
    salaryMin: job.details?.salary_min ?? "",
    salaryMax: job.details?.salary_max ?? "",
    salaryCurrency: job.details?.salary_currency ?? "USD",
    applicationDeadline: job.details?.application_deadline ?? "",
    preferredSkills: (job.details?.preferred_skills ?? []).join(", "),
    isBlind: Boolean(job.is_blind),
    isActive: Boolean(job.is_active),
  }
}

function optionalText(value) {
  const trimmed = value.trim()
  return trimmed || null
}

/**
 * Create/edit form for one recruiter-owned job posting.
 *
 * The parent supplies the initial job and owns the API call, so this
 * component stays free of fabricated defaults and cannot silently create
 * a posting when validation fails. `key` should change with the edited
 * job so the draft does not leak between postings.
 */
export default function JobPostingForm({
  job = null,
  busy = false,
  serverError = "",
  onSubmit,
  onCancel,
}) {
  const [form, setForm] = useState(() => formFromJob(job))
  const [error, setError] = useState("")

  function update(field, value) {
    setForm((current) => ({ ...current, [field]: value }))
    setError("")
  }

  function handleSubmit(event) {
    event.preventDefault()

    const title = form.title.trim()
    const description = form.description.trim()
    const company = form.company.trim()
    const location = form.location.trim()
    const skills = parseSkillsInput(form.skills)

    if (!title) {
      setError("Enter a job title.")
      return
    }
    if (title.length > MAX_TITLE_LENGTH) {
      setError(`A job title cannot be longer than ${MAX_TITLE_LENGTH} characters.`)
      return
    }
    if (!description) {
      setError("Add a job description.")
      return
    }
    if (skills.length > MAX_JOB_SKILLS) {
      setError(`List at most ${MAX_JOB_SKILLS} required skills.`)
      return
    }
    if (company.length > 200 || location.length > 200) {
      setError("Company and location cannot be longer than 200 characters.")
      return
    }
    const salaryMin = form.salaryMin.trim() ? Number(form.salaryMin) : null
    const salaryMax = form.salaryMax.trim() ? Number(form.salaryMax) : null
    if (
      (salaryMin !== null && (!Number.isFinite(salaryMin) || salaryMin < 0)) ||
      (salaryMax !== null && (!Number.isFinite(salaryMax) || salaryMax < 0)) ||
      (salaryMin !== null && salaryMax !== null && salaryMin > salaryMax)
    ) {
      setError("Enter a valid salary range where the minimum does not exceed the maximum.")
      return
    }

    setError("")

    const details = {
      ...(optionalText(form.companyLogoUrl)
        ? { company_logo_url: optionalText(form.companyLogoUrl) }
        : {}),
      ...(form.experienceLevel ? { experience_level: form.experienceLevel } : {}),
      ...(form.experienceYearsMin.trim()
        ? { experience_years_min: Number(form.experienceYearsMin) }
        : {}),
      ...(salaryMin !== null ? { salary_min: salaryMin } : {}),
      ...(salaryMax !== null ? { salary_max: salaryMax } : {}),
      ...(salaryMin !== null || salaryMax !== null
        ? { salary_currency: form.salaryCurrency }
        : {}),
      ...(form.applicationDeadline
        ? { application_deadline: form.applicationDeadline }
        : {}),
      ...(parseSkillsInput(form.preferredSkills).length
        ? { preferred_skills: parseSkillsInput(form.preferredSkills).slice(0, MAX_JOB_SKILLS) }
        : {}),
    }

    onSubmit({
      title,
      description,
      required_skills: skills,
      company: optionalText(form.company),
      location: optionalText(form.location),
      work_mode: form.workMode || null,
      employment_type: form.employmentType || null,
      ...(Object.keys(details).length ? { details } : {}),
      is_blind: form.isBlind,
      is_active: form.isActive,
    })
  }

  const message = error || serverError

  return (
    <form onSubmit={handleSubmit} className="space-y-6" aria-busy={busy || undefined}>
      {message && (
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          {message}
        </div>
      )}

      <Field label="Job title" required>
        <Input
          value={form.title}
          onChange={(event) => update("title", event.target.value)}
          maxLength={MAX_TITLE_LENGTH}
          disabled={busy}
          placeholder="Senior Backend Engineer"
        />
      </Field>

      <Field
        label="Job description"
        required
        hint="Describe the role and responsibilities. This text is used for semantic ranking."
      >
        <Textarea
          rows={7}
          value={form.description}
          onChange={(event) => update("description", event.target.value)}
          disabled={busy}
          placeholder="What the person will do, the team, and the outcomes that matter."
        />
      </Field>

      <Field
        label="Required skills"
        hint="Separate skills with commas or new lines. These drive the 30% skill-compatibility component."
      >
        <Textarea
          rows={3}
          value={form.skills}
          onChange={(event) => update("skills", event.target.value)}
          disabled={busy}
          placeholder="Python, FastAPI, PostgreSQL, Docker"
        />
      </Field>

      <div className="grid gap-5 sm:grid-cols-2">
        <Field label="Company">
          <Input
            value={form.company}
            onChange={(event) => update("company", event.target.value)}
            maxLength={200}
            disabled={busy}
          />
        </Field>
        <Field label="Location">
          <Input
            value={form.location}
            onChange={(event) => update("location", event.target.value)}
            maxLength={200}
            disabled={busy}
            placeholder="Bengaluru, India"
          />
        </Field>
        <Field label="Work mode">
          <Select
            value={form.workMode}
            onChange={(event) => update("workMode", event.target.value)}
            disabled={busy}
          >
            <option value="">Not specified</option>
            {WORK_MODE_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </Select>
        </Field>
        <Field label="Employment type">
          <Select
            value={form.employmentType}
            onChange={(event) => update("employmentType", event.target.value)}
            disabled={busy}
          >
            <option value="">Not specified</option>
            {EMPLOYMENT_TYPE_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </Select>
        </Field>
        <Field label="Experience level">
          <Select
            value={form.experienceLevel}
            onChange={(event) => update("experienceLevel", event.target.value)}
            disabled={busy}
          >
            <option value="">Not specified</option>
            {["student", "entry", "junior", "mid", "senior", "lead", "executive"].map((level) => (
              <option key={level} value={level}>{level[0].toUpperCase() + level.slice(1)}</option>
            ))}
          </Select>
        </Field>
        <Field label="Minimum years of experience">
          <Input
            type="number"
            min="0"
            max="60"
            step="0.5"
            value={form.experienceYearsMin}
            onChange={(event) => update("experienceYearsMin", event.target.value)}
            disabled={busy}
          />
        </Field>
        <Field label="Salary minimum">
          <Input
            type="number"
            min="0"
            step="1000"
            value={form.salaryMin}
            onChange={(event) => update("salaryMin", event.target.value)}
            disabled={busy}
          />
        </Field>
        <Field label="Salary maximum">
          <Input
            type="number"
            min="0"
            step="1000"
            value={form.salaryMax}
            onChange={(event) => update("salaryMax", event.target.value)}
            disabled={busy}
          />
        </Field>
        <Field label="Salary currency">
          <Input
            value={form.salaryCurrency}
            onChange={(event) => update("salaryCurrency", event.target.value.toUpperCase())}
            maxLength={3}
            disabled={busy}
          />
        </Field>
        <Field label="Application deadline">
          <Input
            type="date"
            value={form.applicationDeadline}
            onChange={(event) => update("applicationDeadline", event.target.value)}
            disabled={busy}
          />
        </Field>
        <Field label="Company logo URL">
          <Input
            type="url"
            value={form.companyLogoUrl}
            onChange={(event) => update("companyLogoUrl", event.target.value)}
            disabled={busy}
            placeholder="https://example.com/logo.png"
          />
        </Field>
        <Field label="Preferred skills">
          <Textarea
            rows={2}
            value={form.preferredSkills}
            onChange={(event) => update("preferredSkills", event.target.value)}
            disabled={busy}
            placeholder="Add optional skills"
          />
        </Field>
      </div>

      <div className="space-y-3 rounded-xl border border-ink-200 bg-ink-50/60 p-4">
        <label className="flex items-start gap-3 text-sm font-medium text-ink-900">
          <input
            type="checkbox"
            checked={form.isBlind}
            onChange={(event) => update("isBlind", event.target.checked)}
            disabled={busy}
            className="mt-0.5 size-4 rounded border-ink-300 accent-brand-600"
          />
          <span>
            Blind hiring
            <span className="mt-1 block text-xs font-normal leading-5 text-ink-600">
              Masks candidate names, contact details and locations in ranked results,
              shortlist responses and profile views for this posting.
            </span>
          </span>
        </label>

        <label className="flex items-start gap-3 text-sm font-medium text-ink-900">
          <input
            type="checkbox"
            checked={form.isActive}
            onChange={(event) => update("isActive", event.target.checked)}
            disabled={busy}
            className="mt-0.5 size-4 rounded border-ink-300 accent-brand-600"
          />
          <span>
            Active posting
            <span className="mt-1 block text-xs font-normal leading-5 text-ink-600">
              Inactive postings stay available for review but are marked closed.
            </span>
          </span>
        </label>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" loading={busy}>
          {job ? "Save changes" : "Publish job"}
        </Button>
        <Button type="button" variant="secondary" onClick={onCancel} disabled={busy}>
          Cancel
        </Button>
      </div>
    </form>
  )
}
