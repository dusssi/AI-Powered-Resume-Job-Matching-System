import { useState } from "react"

import Button from "../ui/Button"
import Field from "../ui/Field"
import Input from "../ui/Input"
import Select from "../ui/Select"
import {
  DOMAIN_OPTIONS,
  EXPERIENCE_LEVEL_OPTIONS,
} from "../../utils/recruiter"

const EMPTY_FILTERS = {
  q: "",
  skill: "",
  location: "",
  experienceLevel: "",
  domain: "",
}

function cleanFilters(filters) {
  const cleaned = {}

  for (const key of ["q", "skill", "location", "domain"]) {
    const value = filters[key].trim()
    if (value) cleaned[key] = value
  }

  if (filters.experienceLevel) {
    cleaned.experience_level = filters.experienceLevel
  }

  return cleaned
}

function RecruiterCandidateFilters({ busy = false, onApply }) {
  const [filters, setFilters] = useState(EMPTY_FILTERS)

  function update(field, value) {
    setFilters((current) => ({ ...current, [field]: value }))
  }

  function handleSubmit(event) {
    event.preventDefault()
    onApply(cleanFilters(filters))
  }

  function handleReset() {
    setFilters(EMPTY_FILTERS)
    onApply({})
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5" aria-busy={busy || undefined}>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Field label="Search" hint="Name, headline, location or skill.">
          <Input
            type="search"
            value={filters.q}
            onChange={(event) => update("q", event.target.value)}
            disabled={busy}
            placeholder="e.g. backend engineer"
          />
        </Field>

        <Field label="Skill">
          <Input
            value={filters.skill}
            onChange={(event) => update("skill", event.target.value)}
            disabled={busy}
            placeholder="e.g. Python"
          />
        </Field>

        <Field label="Location">
          <Input
            value={filters.location}
            onChange={(event) => update("location", event.target.value)}
            disabled={busy}
            placeholder="City, state or country"
          />
        </Field>

        <Field label="Experience level">
          <Select
            value={filters.experienceLevel}
            onChange={(event) => update("experienceLevel", event.target.value)}
            disabled={busy}
          >
            <option value="">Any experience level</option>
            {EXPERIENCE_LEVEL_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </Select>
        </Field>

        <Field label="Preferred domain">
          <Select
            value={filters.domain}
            onChange={(event) => update("domain", event.target.value)}
            disabled={busy}
          >
            <option value="">Any domain</option>
            {DOMAIN_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </Select>
        </Field>
      </div>

      <div className="flex flex-wrap gap-3">
        <Button type="submit" loading={busy}>
          Apply filters
        </Button>
        <Button type="button" variant="secondary" onClick={handleReset} disabled={busy}>
          Reset
        </Button>
      </div>
    </form>
  )
}

export default RecruiterCandidateFilters
