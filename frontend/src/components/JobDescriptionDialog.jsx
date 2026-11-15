/**
 * Full job description viewer for one matched job.
 *
 * The advert text always comes from the backend's stored snapshot, and the
 * panel states plainly whether that text is the complete advert or the
 * provider's shortened excerpt. Nothing is presented as complete when it
 * is not.
 */
import { useEffect, useState } from "react"
import Badge from "./ui/Badge"
import Button from "./ui/Button"
import Dialog from "./ui/Dialog"
import Spinner from "./ui/Spinner"
import { getJobDetails } from "../services/api"
import { safeExternalUrl } from "../utils/externalLinks"
import {
  describeJobDescriptionSource,
  parseJobDescription,
} from "../utils/jobDescription"

export default function JobDescriptionDialog({
  open,
  job,
  resumeId,
  onClose,
  onApply,
  applyState,
}) {
  const [details, setDetails] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")
  const [retryKey, setRetryKey] = useState(0)

  const externalId = job?.external_id
  const resumeKey = resumeId ? String(resumeId) : ""

  useEffect(() => {
    if (!open || !externalId || !resumeKey) return undefined

    let cancelled = false
    async function load() {
      try {
        setLoading(true)
        setDetails(null)
        setError("")
        const data = await getJobDetails(externalId, resumeKey)
        if (!cancelled) setDetails(data)
      } catch (err) {
        if (!cancelled) {
          setError(err.message || "Failed to load the job description.")
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    load()
    return () => {
      cancelled = true
    }
  }, [open, externalId, resumeKey, retryKey])

  const originalUrl = safeExternalUrl(details?.url || job?.url)
  const blocks = details ? parseJobDescription(details.description) : []
  const isComplete = Boolean(details?.description_complete)
  const applyEntry = applyState || { status: "idle" }
  const applying = applyEntry.status === "pending"
  const applied = applyEntry.status === "applied"

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={job?.title || "Job description"}
      subtitle={[details?.company || job?.company, details?.location || job?.location]
        .filter(Boolean)
        .join(" \u00b7 ")}
      headerExtra={
        details ? (
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={isComplete ? "success" : "warning"}>
              {isComplete ? "Full advert" : "Provider excerpt"}
            </Badge>
            <span className="text-xs text-ink-500">
              {details.description_characters.toLocaleString()} characters
            </span>
          </div>
        ) : null
      }
      footer={
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          {originalUrl ? (
            <a
              href={originalUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="text-sm font-medium text-brand-700 underline decoration-brand-300 underline-offset-2 hover:text-brand-800"
            >
              Open original advert
            </a>
          ) : (
            <span className="text-sm text-ink-500">
              Original advert link unavailable
            </span>
          )}
          <Button
            variant="primary"
            onClick={() => onApply?.(job)}
            loading={applying}
            disabled={applied}
          >
            {applied ? "Applied" : applying ? "Submitting" : "Apply Now"}
          </Button>
        </div>
      }
    >
      {loading ? (
        <div className="flex items-center gap-3 py-8 text-sm text-ink-600">
          <Spinner />
          Loading the job description…
        </div>
      ) : error ? (
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4">
          <p className="text-sm font-medium text-rose-800">{error}</p>
          <Button
            variant="secondary"
            size="sm"
            className="mt-3"
            onClick={() => setRetryKey((current) => current + 1)}
          >
            Try again
          </Button>
        </div>
      ) : (
        <>
          {details ? (
            <p
              className={
                isComplete
                  ? "rounded-xl border border-ink-200 bg-ink-50 px-4 py-3 text-sm text-ink-700"
                  : "rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900"
              }
            >
              {describeJobDescriptionSource(details)}
            </p>
          ) : null}

          {blocks.length === 0 ? (
            <p className="mt-4 text-sm text-ink-600">
              This job has no advert text stored.
            </p>
          ) : (
            <div className="mt-4 space-y-3 text-sm leading-6 text-ink-800">
              {blocks.map((block, index) =>
                block.type === "bullet" ? (
                  <ul
                    key={`${block.type}-${index}`}
                    className="ml-5 list-disc space-y-1"
                  >
                    <li>{block.text}</li>
                  </ul>
                ) : (
                  <p key={`${block.type}-${index}`}>{block.text}</p>
                )
              )}
            </div>
          )}
        </>
      )}
    </Dialog>
  )
}
