import { useState } from "react"
import { Link } from "react-router-dom"

import Badge from "../ui/Badge"
import Button from "../ui/Button"
import Card from "../ui/Card"
import Field from "../ui/Field"
import Select from "../ui/Select"
import Textarea from "../ui/Textarea"
import {
  SHORTLIST_STATUS_OPTIONS,
  SHORTLIST_NOTE_MAX,
  formatDate,
  shortlistStatusLabel,
  shortlistStatusTone,
} from "../../utils/recruiter"

/**
 * One persisted shortlist row with its status and recruiter note.
 * Saves use the backend's upsert and always send both fields, so a note
 * is never silently dropped when only the status changes.
 */
export default function ShortlistEntryCard({
  entry,
  jobId,
  blind = false,
  busy = false,
  onSave,
  onRemove,
}) {
  // The parent keys this card by the server's updated_at, so a saved
  // entry remounts with the authoritative status and note. Keeping the
  // draft in local state lets the recruiter edit without a parent write
  // on every keystroke.
  const [status, setStatus] = useState(entry.status)
  const [note, setNote] = useState(entry.note ?? "")
  const [error, setError] = useState("")

  // Defense in depth: the API masks candidate_name for a blind posting,
  // and the view enforces the same rule.
  const displayName = blind ? "Hidden candidate" : entry.candidate_name

  async function handleSave(event) {
    event.preventDefault()

    if (note.length > SHORTLIST_NOTE_MAX) {
      setError(`A review note cannot be longer than ${SHORTLIST_NOTE_MAX} characters.`)
      return
    }

    setError("")

    try {
      await onSave(entry, status, note.trim() || null)
    } catch (saveError) {
      setError(saveError?.message || "Unable to save this review.")
    }
  }

  async function handleRemove() {
    const confirmed = window.confirm(
      `Remove ${displayName} from this shortlist?`,
    )
    if (!confirmed) return

    setError("")

    try {
      await onRemove(entry)
    } catch (removeError) {
      setError(removeError?.message || "Unable to remove this shortlist entry.")
    }
  }

  return (
    <Card className="p-5">
      <form onSubmit={handleSave} className="space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-base font-semibold text-ink-950">
                {displayName}
              </h3>
              <Badge tone={shortlistStatusTone(entry.status)}>
                {shortlistStatusLabel(entry.status)}
              </Badge>
              {blind && <Badge tone="info">Blind review</Badge>}
            </div>
            <p className="mt-1 text-xs text-ink-500">
              {entry.updated_at ? `Last updated ${formatDate(entry.updated_at)}` : "Review saved."}
            </p>
          </div>
          <Link
            to={`/recruiter/jobs/${jobId}/candidates/${entry.candidate_ref ?? entry.candidate_user_id}`}
            className="text-sm font-medium text-brand-700 hover:text-brand-800"
          >
            Open profile
          </Link>
        </div>

        {error && (
          <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
            {error}
          </p>
        )}

        <div className="grid gap-4 sm:grid-cols-[minmax(0,220px)_minmax(0,1fr)]">
          <Field label={`Review status for ${displayName}`}>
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
            label={`Review note for ${displayName}`}
            hint={`${note.length}/${SHORTLIST_NOTE_MAX} characters. Visible only to you.`}
          >
            <Textarea
              rows={3}
              value={note}
              maxLength={SHORTLIST_NOTE_MAX}
              onChange={(event) => setNote(event.target.value)}
              disabled={busy}
              placeholder="Evidence from the profile, follow-up questions, or interview notes."
            />
          </Field>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button type="submit" size="sm" loading={busy}>
            Save review
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={handleRemove}
            disabled={busy}
            aria-label={`Remove ${displayName} from the shortlist`}
          >
            Remove
          </Button>
        </div>
      </form>
    </Card>
  )
}
