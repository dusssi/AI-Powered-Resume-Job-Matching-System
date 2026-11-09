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
  preferredSkills: "",
  company: "",
  location: "",
  workMode: "",
  employmentType: "",
  isBlind: false,
  isActive: true,
}

function formFromJob(job) {
  if (!job) return EMPTY_FORM

  return {
    title: job.title ?? "",
    description: job.description ?? "",
    skills: (job.required_skills ?? []).join(", "),
    preferredSkills: (job.preferred_skills ?? []).join(", "),
    company: job.company ?? "",
    location: job.location ?? "",
    workMode: job.work_mode ?? "",
    employmentType: job.employment_type ?? "",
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
    const preferredSkills = parseSkillsInput(form.preferredSkills)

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
    if (preferredSkills.length > MAX_JOB_SKILLS) {
      setError(`List at most ${MAX_JOB_SKILLS} preferred skills.`)
      return
    }
    if (company.length > 200 || location.length > 200) {
      setError("Company and location cannot be longer than 200 characters.")
      return
    }

    setError("")
    onSubmit({
      title,
      description,
      required_skills: skills,
      preferred_skills: preferredSkills,
      company: optionalText(form.company),
      location: optionalText(form.location),
      work_mode: form.workMode || null,
      employment_type: form.employmentType || null,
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
        hint="Separate skills with commas or new lines. Only these drive the 30% skill-compatibility component."
      >
        <Textarea
          rows={3}
          value={form.skills}
          onChange={(event) => update("skills", event.target.value)}
          disabled={busy}
          placeholder="Python, FastAPI, PostgreSQL, Docker"
        />
      </Field>

      <Field
        label="Preferred skills"
        hint="Optional qualifications are shown separately and never treated as required or included in the 70/30 match score."
      >
        <Textarea
          rows={3}
          value={form.preferredSkills}
          onChange={(event) => update("preferredSkills", event.target.value)}
          disabled={busy}
          placeholder="Kubernetes, Terraform"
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
