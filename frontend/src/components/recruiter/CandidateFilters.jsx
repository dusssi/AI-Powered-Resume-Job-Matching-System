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

function cleanFilters(filters, blind) {
  const cleaned = {}

  const allowedKeys = blind ? ["skill"] : ["q", "skill", "location", "domain"]
  for (const key of allowedKeys) {
    const value = filters[key].trim()
    if (value) cleaned[key] = value
  }

  if (filters.experienceLevel) {
    cleaned.experience_level = filters.experienceLevel
  }

  return cleaned
}

function RecruiterCandidateFilters({ busy = false, blind = false, onApply }) {
  const [filters, setFilters] = useState(EMPTY_FILTERS)

  function update(field, value) {
    setFilters((current) => ({ ...current, [field]: value }))
  }

  function handleSubmit(event) {
    event.preventDefault()
    onApply(cleanFilters(filters, blind))
  }

  function handleReset() {
    setFilters(EMPTY_FILTERS)
    onApply({})
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5" aria-busy={busy || undefined}>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Field
          label="Search"
          hint={blind ? "Unavailable during blind review." : "Search submitted application text."}
        >
          <Input
            type="search"
            value={filters.q}
            onChange={(event) => update("q", event.target.value)}
            disabled={busy || blind}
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

        <Field label="Location" hint="Unavailable until candidate profile sharing is configured.">
          <Input
            value={filters.location}
            onChange={(event) => update("location", event.target.value)}
            disabled
            placeholder="City, state or country"
          />
        </Field>

        <Field
          label="Experience level"
          hint="Unavailable until candidate profile sharing is configured."
        >
          <Select
            value={filters.experienceLevel}
            onChange={(event) => update("experienceLevel", event.target.value)}
            disabled
          >
            <option value="">Any experience level</option>
            {EXPERIENCE_LEVEL_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </Select>
        </Field>

        <Field
          label="Preferred domain"
          hint="Unavailable until candidate profile sharing is configured."
        >
          <Select
            value={filters.domain}
            onChange={(event) => update("domain", event.target.value)}
            disabled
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
