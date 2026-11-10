export default function GapPriorityList({ assessments = [], methodology = "" }) {
  const items = assessments.filter((item) => item.status !== "matched")
  if (!items.length) return null
  return (
    <section aria-label="Job requirement priorities">
      <h3 className="text-sm font-semibold text-gray-900">Job requirement priority signals</h3>
      {methodology ? <p className="mt-1 text-xs text-gray-600">{methodology}</p> : null}
      <ul className="mt-2 space-y-2">
        {items.map((item) => (
          <li key={item.skill} className="rounded-lg border border-gray-100 p-3 text-sm">
            <span className="font-semibold">{item.skill}</span>
            <span className="ml-2 rounded-full bg-gray-100 px-2 py-1 text-xs">{item.priority} priority</span>
            <span className="ml-2 text-xs text-gray-600">{item.status === "underrepresented" ? "Beginner proficiency recorded" : "Not detected in candidate evidence"}</span>
            {item.priority_reason ? <p className="mt-1 text-xs text-gray-600">{item.priority_reason}</p> : null}
            {item.job_evidence ? <blockquote className="mt-1 border-l-2 border-gray-200 pl-2 text-xs text-gray-500">{item.job_evidence}</blockquote> : null}
          </li>
        ))}
      </ul>
    </section>
  )
}
