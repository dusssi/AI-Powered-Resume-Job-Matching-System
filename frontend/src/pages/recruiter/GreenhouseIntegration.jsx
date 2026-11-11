import { useCallback, useEffect, useState } from "react"
import { getGreenhouseStatus, syncGreenhouseEntity } from "../../services/greenhouseService"

const syncActions = [
  { id: "jobs", title: "Public job posts", description: "Import live, non-internal job posts into this recruiter workspace." },
  { id: "candidates", title: "Candidate ID mappings", description: "Synchronize external candidate IDs only. Names, emails and resume contents are not stored." },
  { id: "applications", title: "Application mappings", description: "Synchronize external application IDs, job/candidate IDs and status metadata only." },
]

function formatDate(value) {
  if (!value) return "Never"
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? "Unknown" : date.toLocaleString()
}

export default function GreenhouseIntegration() {
  const [status, setStatus] = useState(null)
  const [loading, setLoading] = useState(true)
  const [activeSync, setActiveSync] = useState(null)
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")

  const loadStatus = useCallback(async () => {
    setError("")
    try {
      const next = await getGreenhouseStatus()
      setStatus(next)
    } catch (err) {
      setError(err.message || "Unable to load Greenhouse integration status.")
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    getGreenhouseStatus()
      .then((next) => { if (active) setStatus(next) })
      .catch((err) => { if (active) setError(err.message || "Unable to load Greenhouse integration status.") })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  async function handleSync(entity) {
    setActiveSync(entity)
    setError("")
    setNotice("")
    try {
      const result = await syncGreenhouseEntity(entity)
      setNotice(`${entity[0].toUpperCase() + entity.slice(1)} sync ${result.status}. ${result.items_created} created, ${result.items_updated} updated, ${result.items_skipped} skipped.`)
      await loadStatus()
    } catch (err) {
      await loadStatus()
      setError(err.message || "Greenhouse sync failed.")
    } finally {
      setActiveSync(null)
    }
  }

  const stateLabel = status?.connection_state === "verified"
    ? "Connected and verified"
    : status?.connection_state === "configured_unverified"
      ? "Credentials configured · verification pending"
      : "Not configured"

  return (
    <main className="mx-auto w-full max-w-6xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
      <header className="space-y-2">
        <p className="text-xs font-semibold uppercase tracking-[0.18em] text-brand-700">Recruiter workspace</p>
        <h1 className="text-3xl font-semibold tracking-tight text-ink-950">Integration center</h1>
        <p className="max-w-3xl text-sm leading-6 text-ink-600">
          Manage server-side ATS connections and review safe synchronization history. OAuth credentials stay on the backend and are never sent to the browser.
        </p>
      </header>

      {error && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>}
      {notice && <div role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{notice}</div>}

      <section className="rounded-2xl border border-ink-200 bg-white p-5 shadow-sm sm:p-6" aria-labelledby="greenhouse-heading">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h2 id="greenhouse-heading" className="text-xl font-semibold text-ink-950">Greenhouse Harvest v3</h2>
            <p className="mt-1 text-sm text-ink-600">Read-only synchronization with idempotent external-ID mappings.</p>
          </div>
          <span className={`rounded-full px-3 py-1 text-xs font-semibold ${status?.connection_state === "verified" ? "bg-emerald-50 text-emerald-800" : status?.configured ? "bg-amber-50 text-amber-800" : "bg-ink-100 text-ink-700"}`}>
            {loading ? "Checking…" : stateLabel}
          </span>
        </div>

        {status && (
          <>
            <div className="mt-5 grid gap-3 sm:grid-cols-3">
              {syncActions.map((action) => (
                <div key={action.id} className="rounded-xl border border-ink-200 bg-canvas/60 p-4">
                  <p className="text-2xl font-semibold tabular-nums text-ink-950">{status.mapping_counts?.[action.id] ?? 0}</p>
                  <p className="mt-1 text-sm font-semibold text-ink-800">{action.title}</p>
                </div>
              ))}
            </div>

            <div className="mt-5 rounded-xl bg-ink-50 p-4">
              <h3 className="text-sm font-semibold text-ink-900">Required permissions</h3>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-ink-700">
                {(status.required_permissions || []).map((permission) => <li key={permission}>{permission}</li>)}
              </ul>
              {status.authorizing_user_configured === false && (
                <p className="mt-3 text-xs leading-5 text-amber-800">No explicit authorizing-user ID is configured. The Greenhouse integration identity must still have Site Admin access for list endpoints.</p>
              )}
            </div>

            <div className="mt-5 grid gap-3 md:grid-cols-3">
              {syncActions.map((action) => (
                <article key={action.id} className="rounded-xl border border-ink-200 p-4">
                  <h3 className="font-semibold text-ink-900">{action.title}</h3>
                  <p className="mt-2 min-h-12 text-sm leading-5 text-ink-600">{action.description}</p>
                  <p className="mt-3 text-xs text-ink-500">Last sync: {formatDate(status.last_syncs?.[action.id]?.completed_at)}</p>
                  <button
                    type="button"
                    disabled={!status.configured || loading || Boolean(activeSync)}
                    onClick={() => handleSync(action.id)}
                    className="mt-4 inline-flex min-h-10 w-full items-center justify-center rounded-xl bg-brand-700 px-4 py-2 text-sm font-semibold text-white transition hover:bg-brand-800 disabled:cursor-not-allowed disabled:bg-ink-300"
                  >
                    {activeSync === action.id ? "Syncing…" : `Sync ${action.id}`}
                  </button>
                </article>
              ))}
            </div>
          </>
        )}
      </section>

      <section className="rounded-2xl border border-ink-200 bg-white p-5 shadow-sm sm:p-6">
        <h2 className="text-lg font-semibold text-ink-950">External candidate export</h2>
        <p className="mt-2 text-sm leading-6 text-ink-600">
          External writes are currently disabled. They require application-specific candidate consent, recruiter confirmation, an approved resume version, a mapped Greenhouse job and idempotent reconciliation after uncertain API responses.
        </p>
        <p className="mt-3 text-xs text-ink-500">No candidate data is sent to Greenhouse by the synchronization buttons above.</p>
      </section>

      <div className="flex justify-end">
        <button type="button" onClick={loadStatus} disabled={loading || Boolean(activeSync)} className="min-h-10 rounded-xl border border-ink-300 bg-white px-4 py-2 text-sm font-semibold text-ink-800 hover:bg-ink-50 disabled:opacity-50">
          Refresh status
        </button>
      </div>
    </main>
  )
}
