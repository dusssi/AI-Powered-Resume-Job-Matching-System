function formatActivityDate(value) {
  if (!value) return "Date unavailable"
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return "Date unavailable"
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date)
}

export default function ActivityFeed({ title = "Recent activity", items = [], loading = false, error = "", onRetry, emptyMessage = "Activity will appear here when you use the workspace." }) {
  return (
    <section aria-label={title} className="rounded-2xl border border-ink-200 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold text-ink-950">{title}</h2>
        {onRetry && error ? <button type="button" onClick={onRetry} className="rounded-lg border border-ink-200 px-3 py-2 text-xs font-semibold text-ink-700 hover:bg-ink-50">Try again</button> : null}
      </div>
      {loading ? <p role="status" className="mt-4 text-sm text-ink-500">Loading recent activity…</p> : null}
      {!loading && error ? <p role="alert" className="mt-4 rounded-lg bg-rose-50 p-3 text-sm text-rose-800">{error}</p> : null}
      {!loading && !error && items.length === 0 ? <p className="mt-4 rounded-lg bg-ink-50 p-4 text-sm leading-6 text-ink-600">{emptyMessage}</p> : null}
      {!loading && !error && items.length > 0 ? (
        <ol className="mt-4 space-y-3">
          {items.map((item) => (
            <li key={item.id} className="flex gap-3 border-b border-ink-100 pb-3 last:border-0 last:pb-0">
              <span aria-hidden="true" className="mt-1 size-2 shrink-0 rounded-full bg-brand-600" />
              <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold text-ink-900">{item.title}</p>
                {item.description ? <p className="mt-1 text-sm leading-5 text-ink-600">{item.description}</p> : null}
                <time className="mt-1 block text-xs text-ink-500" dateTime={item.timestamp || undefined}>{formatActivityDate(item.timestamp)}</time>
              </div>
            </li>
          ))}
        </ol>
      ) : null}
    </section>
  )
}
