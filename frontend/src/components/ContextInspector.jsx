export default function ContextInspector({ sources = [], toolCalls = 0 }) {
  if (toolCalls < 1) return null
  return (
    <details className="mt-3 border-t border-ink-100 pt-2 text-left">
      <summary className="cursor-pointer text-[11px] font-semibold text-ink-600 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600">
        Inspect data used ({toolCalls} {toolCalls === 1 ? "tool" : "tools"})
      </summary>
      {sources.length === 0 ? (
        <p className="mt-2 text-xs leading-5 text-ink-500">Context details are not available for this saved reply.</p>
      ) : (
        <ul className="mt-2 space-y-2">
          {sources.map((source, index) => (
            <li key={`${source.tool_name || source.label}-${index}`} className="rounded-lg bg-ink-50 p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs font-semibold text-ink-800">{source.label || "Career data lookup"}</p>
                <span className="text-[10px] font-medium uppercase tracking-wide text-ink-500">{source.status || "available"}</span>
              </div>
              <p className="mt-1 text-xs leading-5 text-ink-600">{source.summary}</p>
              {source.details?.length ? <ul className="mt-2 list-disc space-y-1 pl-4 text-[11px] leading-5 text-ink-500">{source.details.map((detail, detailIndex) => <li key={detailIndex}>{detail}</li>)}</ul> : null}
            </li>
          ))}
        </ul>
      )}
      <p className="mt-2 text-[10px] leading-4 text-ink-500">Only the data lookup summary is shown here. Your full resume text is not displayed in this inspector.</p>
    </details>
  )
}
