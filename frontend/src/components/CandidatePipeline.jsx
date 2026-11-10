const STAGES = [
  { key: "applied", label: "Applied" },
  { key: "assessment", label: "Assessment" },
  { key: "in_review", label: "In review" },
  { key: "interview", label: "Interview" },
  { key: "offer", label: "Offer" },
  { key: "rejected", label: "Rejected" },
]

export default function CandidatePipeline({ byStatus = {} }) {
  const applied = Number(byStatus.applied || 0) + Number(byStatus.submitted || 0)
  const counts = STAGES.map((stage) => ({
    ...stage,
    count: stage.key === "applied" ? applied : Number(byStatus[stage.key] || 0),
  }))
  const total = counts.reduce((sum, stage) => sum + stage.count, 0)

  return (
    <section aria-label="Application pipeline" className="mt-4 rounded-xl border border-ink-200 bg-white p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="text-sm font-semibold text-ink-900">Application pipeline</h3>
        <p className="text-xs text-ink-500">{total} recruiter-visible applications</p>
      </div>
      <ul className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-6">
        {counts.map((stage) => (
          <li key={stage.key} className="rounded-lg bg-ink-50 p-3">
            <p className="text-xl font-bold tabular-nums text-ink-950">{stage.count}</p>
            <p className="mt-1 text-xs font-medium text-ink-600">{stage.label}</p>
          </li>
        ))}
      </ul>
      <p className="mt-3 text-[11px] leading-5 text-ink-500">Counts reflect persisted application statuses, not predicted hiring outcomes. Saved-only opportunities are excluded.</p>
    </section>
  )
}
