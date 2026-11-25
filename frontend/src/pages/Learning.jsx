import { useEffect, useState } from "react"
import { Link } from "react-router-dom"

import Badge from "../components/ui/Badge"
import Button from "../components/ui/Button"
import Card from "../components/ui/Card"
import Select from "../components/ui/Select"
import Skeleton from "../components/ui/Skeleton"
import LearningExplorer from "../components/LearningExplorer"
import { useAuth } from "../context/authContext"
import {
  deleteLearningItem,
  listLearningItems,
  updateLearningItemStatus,
} from "../services/learningProgressService"

const STATUS_OPTIONS = [
  ["saved", "Saved"],
  ["planned", "Planned"],
  ["started", "Started"],
  ["completed", "Completed"],
]

const STATUS_LABELS = Object.fromEntries(STATUS_OPTIONS)

const STATUS_TONES = {
  saved: "neutral",
  planned: "info",
  started: "warning",
  completed: "success",
}

const RESOURCE_TYPE_LABELS = {
  documentation: "Documentation",
  course: "Course",
  tutorial: "Tutorial",
}

function LearningPage() {
  const { user } = useAuth()
  const [items, setItems] = useState(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState("")
  const [feedback, setFeedback] = useState(null)
  const [retryKey, setRetryKey] = useState(0)

  // The loader is defined inside the effect so that no
  // state is set synchronously during the effect phase.
  useEffect(() => {
    let active = true
    const controller = new AbortController()

    async function load() {
      try {
        const data = await listLearningItems({
          signal: controller.signal,
        })
        if (!active) return
        setItems(data?.items ?? [])
        setLoadError("")
      } catch (err) {
        if (!active || err?.name === "AbortError") return
        setLoadError(
          err?.message || "Unable to load your learning progress."
        )
        setItems(null)
      } finally {
        if (active) setLoading(false)
      }
    }

    load()

    return () => {
      active = false
      controller.abort()
    }
  }, [retryKey])

  function handleRetry() {
    setLoadError("")
    setLoading(true)
    setRetryKey((value) => value + 1)
  }

  async function handleStatusChange(item, status) {
    const previousStatus = item.status

    setFeedback(null)
    setItems((current) =>
      (current ?? []).map((entry) =>
        entry.id === item.id ? { ...entry, status } : entry
      )
    )

    try {
      await updateLearningItemStatus(item.id, status)
      setFeedback({
        type: "notice",
        message: `Updated "${item.skill}" to ${STATUS_LABELS[status]}.`,
      })
    } catch (err) {
      setItems((current) =>
        (current ?? []).map((entry) =>
          entry.id === item.id
            ? { ...entry, status: previousStatus }
            : entry
        )
      )
      setFeedback({
        type: "error",
        message: err?.message || "Could not update the learning status.",
      })
    }
  }

  async function handleDelete(item) {
    setFeedback(null)
    setItems((current) =>
      (current ?? []).filter((entry) => entry.id !== item.id)
    )

    try {
      await deleteLearningItem(item.id)
      setFeedback({
        type: "notice",
        message: `Removed "${item.skill}" from your learning plan.`,
      })
    } catch (err) {
      // The removal may not have persisted; reload the
      // authoritative list rather than guessing.
      setFeedback({
        type: "error",
        message: err?.message || "Could not remove the learning item.",
      })
      setRetryKey((value) => value + 1)
    }
  }

  return (
    <main className="min-h-screen bg-canvas px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
      <div className="mx-auto max-w-6xl">
        <header className="mb-8">
          <p className="text-sm font-medium uppercase tracking-wide text-ink-500">
            CareerMatch AI
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-ink-950 sm:text-3xl">
            My Learning
          </h1>
          <p className="mt-2 text-ink-600">
            Resources you saved from skill-gap analysis
            {user?.name ? `, ${user.name}` : ""}. Statuses are
            tracked honestly — nothing is marked complete
            automatically.
          </p>
        </header>

        <LearningExplorer onSaved={handleRetry} />
        <h2 className="mb-4 text-xl font-semibold">Saved roadmap</h2>
        {items?.length > 0 && <div className="mb-5 rounded-xl border border-brand-200 bg-brand-50 p-4"><label htmlFor="roadmap-progress" className="block text-sm font-medium">{items.filter(item => item.status === "completed").length} of {items.length} saved resources completed</label><progress id="roadmap-progress" className="mt-2 h-2 w-full accent-brand-600" max={items.length} value={items.filter(item => item.status === "completed").length} /></div>}
        {feedback?.type === "error" && (
          <div
            role="alert"
            className="mb-6 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800"
          >
            {feedback.message}
          </div>
        )}

        {feedback?.type === "notice" && (
          <p
            role="status"
            className="mb-6 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800"
          >
            {feedback.message}
          </p>
        )}

        {loading ? (
          <div className="space-y-4" aria-busy="true">
            <Skeleton className="h-28 w-full" />
            <Skeleton className="h-28 w-full" />
            <Skeleton className="h-28 w-full" />
            <p role="status" className="sr-only">
              Loading your learning progress...
            </p>
          </div>
        ) : loadError && !items ? (
          <Card className="p-8 text-center">
            <p className="font-semibold text-ink-900">
              We couldn't load your learning progress.
            </p>
            <p className="mt-1 text-sm text-ink-600">{loadError}</p>
            <Button
              variant="secondary"
              size="sm"
              className="mt-4"
              onClick={handleRetry}
            >
              Try again
            </Button>
          </Card>
        ) : items && items.length === 0 ? (
          <Card className="p-10 text-center">
            <h2 className="text-xl font-semibold text-ink-950">
              No saved learning resources yet
            </h2>
            <p className="mt-2 text-sm leading-6 text-ink-600">
              Run a skill-gap analysis from your dashboard and
              save a recommended resource to start tracking it
              here.
            </p>
            <Link to="/dashboard">
              <Button variant="secondary" size="sm" className="mt-5">
                Go to your dashboard
              </Button>
            </Link>
          </Card>
        ) : (
          <>
            <ul className="space-y-4">
              {(items ?? []).map((item) => (
                <li key={item.id}>
                  <Card className="p-5">
                    <div className="flex flex-wrap items-start justify-between gap-4">
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <h2 className="text-base font-semibold text-ink-950">
                            {item.skill}
                          </h2>
                          <Badge
                            tone={STATUS_TONES[item.status] || "neutral"}
                          >
                            {STATUS_LABELS[item.status] || item.status}
                          </Badge>
                        </div>

                        {item.resource_url ? (
                          <a
                            href={item.resource_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="mt-1 inline-block font-medium text-brand-700 underline hover:text-brand-800"
                          >
                            {item.resource_title}
                          </a>
                        ) : (
                          <p className="mt-1 text-sm text-ink-600">
                            {item.resource_title}
                          </p>
                        )}

                        <p className="mt-1 text-sm text-ink-500">
                          {item.resource_provider}
                          {item.resource_type &&
                            ` · ${
                              RESOURCE_TYPE_LABELS[item.resource_type] ||
                              item.resource_type
                            }`}
                        </p>
                      </div>

                      <div className="flex shrink-0 flex-wrap items-center gap-2">
                        <Select
                          aria-label={`Update learning status for ${item.skill}`}
                          value={item.status}
                          onChange={(event) =>
                            handleStatusChange(item, event.target.value)
                          }
                          className="w-auto"
                        >
                          {STATUS_OPTIONS.map(([value, label]) => (
                            <option key={value} value={value}>
                              {label}
                            </option>
                          ))}
                        </Select>

                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => handleDelete(item)}
                        >
                          Remove
                        </Button>
                      </div>
                    </div>
                  </Card>
                </li>
              ))}
            </ul>

            {items && items.length > 0 && (
              <p className="mt-6 text-center text-sm text-ink-500">
                {items.length}{" "}
                {items.length === 1 ? "resource" : "resources"} saved
              </p>
            )}
          </>
        )}
      </div>
    </main>
  )
}

export default LearningPage
