import { useState } from "react"

import Badge from "../ui/Badge"
import Button from "../ui/Button"
import Card from "../ui/Card"
import Field from "../ui/Field"
import Select from "../ui/Select"
import Textarea from "../ui/Textarea"
import {
  SHORTLIST_NOTE_MAX,
  SHORTLIST_STATUS_OPTIONS,
  formatDate,
  shortlistStatusLabel,
  shortlistStatusTone,
} from "../../utils/recruiter"

/**
 * Create or update the shortlist entry for the candidate whose profile
 * is open. The backend endpoint is an upsert of status + note, so this
 * form always sends both persisted fields together.
 */
export default function ShortlistEditor({
  candidateName,
  entry = null,
  busy = false,
  onSave,
  onRemove,
}) {
  // The page keys this editor by the entry's updated_at (or "new"), so
  // a saved server response remounts it with the authoritative values.
  const [status, setStatus] = useState(entry?.status ?? "new")
  const [note, setNote] = useState(entry?.note ?? "")
  const [error, setError] = useState("")

  async function handleSave(event) {
    event.preventDefault()

    if (note.length > SHORTLIST_NOTE_MAX) {
      setError(`A review note cannot be longer than ${SHORTLIST_NOTE_MAX} characters.`)
      return
    }

    setError("")

    try {
      await onSave(status, note.trim() || null)
    } catch (saveError) {
      setError(saveError?.message || "Unable to save this review.")
    }
  }

  async function handleRemove() {
    const confirmed = window.confirm(
      `Remove ${candidateName} from this shortlist?`,
    )
    if (!confirmed) return

    setError("")

    try {
      await onRemove()
    } catch (removeError) {
      setError(removeError?.message || "Unable to remove this shortlist entry.")
    }
  }

  return (
    <Card className="p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold tracking-tight text-ink-950">
            Shortlist and review
          </h2>
          <p className="mt-1 text-sm text-ink-600">
            {entry
              ? "Update the review state or note. Both are saved together."
              : "This candidate is not on the shortlist yet."}
          </p>
        </div>
        {entry && (
          <Badge tone={shortlistStatusTone(entry.status)}>
            {shortlistStatusLabel(entry.status)}
          </Badge>
        )}
      </div>

      {entry && (
        <p className="mt-2 text-xs text-ink-500">
          {entry.updated_at ? `Last updated ${formatDate(entry.updated_at)}` : "Review saved."}
        </p>
      )}

      {error && (
        <p role="alert" className="mt-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          {error}
        </p>
      )}

      <form onSubmit={handleSave} className="mt-5 space-y-4">
        <Field label="Review status">
          <Select
            value={status}
            onChange={(event) => setStatus(event.target.value)}
            disabled={busy}
          >
            {SHORTLIST_STATUS_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </Select>
        </Field>

        <Field
          label="Review note"
          hint={`${note.length}/${SHORTLIST_NOTE_MAX} characters. Visible only to you.`}
        >
          <Textarea
            rows={4}
            value={note}
            maxLength={SHORTLIST_NOTE_MAX}
            onChange={(event) => setNote(event.target.value)}
            disabled={busy}
            placeholder="Evidence, open questions, or next steps for this candidate."
          />
        </Field>

        <div className="flex flex-wrap gap-2">
          <Button type="submit" loading={busy}>
            {entry ? "Save review" : "Add to shortlist"}
          </Button>
          {entry && (
            <Button
              type="button"
              variant="ghost"
              onClick={handleRemove}
              disabled={busy}
            >
              Remove from shortlist
            </Button>
          )}
        </div>
      </form>
    </Card>
  )
}
