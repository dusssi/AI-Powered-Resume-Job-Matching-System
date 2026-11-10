import { useMemo } from "react"
import Card from "./ui/Card"
import Button from "./ui/Button"

const CATEGORY_LABELS = {
  summary: "Professional summary", skill: "Skills and technologies", experience: "Work experience",
  employer: "Employer names", job_title: "Job titles", employment_dates: "Employment dates",
  education: "Education and qualifications", project: "Projects", certification: "Certifications",
  achievement: "Achievements and outcomes",
}
const REVIEW_LABELS = {
  unreviewed: "Needs review", confirmed: "Candidate confirmed", corrected: "Candidate corrected",
  rejected: "Rejected by candidate", uncertain: "Marked uncertain",
}

export default function ParsedFieldReview({ facts = [], corrections = {}, onCorrectionChange, onReviewFact, busy = "" }) {
  const grouped = useMemo(() => {
    const result = new Map()
    for (const fact of facts) {
      const items = result.get(fact.category) || []
      items.push(fact)
      result.set(fact.category, items)
    }
    return result
  }, [facts])
  const categories = [...grouped.keys()].sort((a, b) => {
    const ai = Object.keys(CATEGORY_LABELS).indexOf(a)
    const bi = Object.keys(CATEGORY_LABELS).indexOf(b)
    return (ai < 0 ? 999 : ai) - (bi < 0 ? 999 : bi)
  })

  if (!facts.length) return <Card className="space-y-3 p-5"><p>No facts could be extracted. Review the original resume and add information through your profile if needed.</p></Card>

  return categories.map((category) => (
    <Card key={category} className="space-y-4 p-5">
      <h2 className="text-lg font-semibold">{CATEGORY_LABELS[category] || category}</h2>
      {grouped.get(category).map((fact) => (
        <article key={fact.id} className="space-y-3 rounded-lg border border-ink-200 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-medium">{fact.effective_value || fact.extracted_value}</p>
            <span className="rounded-full bg-ink-50 px-3 py-1 text-xs">{REVIEW_LABELS[fact.review_status] || "Needs review"}</span>
          </div>
          {fact.review_status === "corrected" ? <p className="text-sm text-ink-600">Extracted text: {fact.extracted_value}</p> : null}
          <p className="text-xs text-ink-500">Extraction status: {fact.extraction_status} · Confidence: unknown, not factual verification</p>
          <details className="rounded bg-ink-50 p-3">
            <summary className="cursor-pointer text-sm font-medium">Inspect source evidence</summary>
            {fact.evidence_excerpt ? <blockquote className="mt-2 whitespace-pre-wrap border-l-2 border-ink-300 pl-3 text-sm">{fact.evidence_excerpt}</blockquote> : <p className="mt-2 text-sm text-amber-800">No usable source excerpt was found. Check the original PDF before confirming or correcting this item.</p>}
            <p className="mt-2 text-xs text-ink-500">{fact.page_number ? `PDF page ${fact.page_number}` : "Source page unknown"}</p>
          </details>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" disabled={busy !== ""} onClick={() => onReviewFact(fact, "confirm")}>Confirm</Button>
            <Button size="sm" variant="secondary" disabled={busy !== ""} onClick={() => onReviewFact(fact, "reject")}>Reject</Button>
            <Button size="sm" variant="secondary" disabled={busy !== ""} onClick={() => onReviewFact(fact, "uncertain")}>Mark uncertain</Button>
          </div>
          <label className="block text-sm font-medium">Correct this extracted value
            <input className="mt-1 block w-full rounded-lg border border-ink-200 p-2" value={corrections[fact.id] ?? (fact.review_status === "corrected" ? fact.corrected_value : "")} onChange={(event) => onCorrectionChange(fact.id, event.target.value)} maxLength={4000} aria-label={`Correct ${CATEGORY_LABELS[category] || category} fact`} />
          </label>
          <Button size="sm" variant="secondary" disabled={busy !== ""} onClick={() => onReviewFact(fact, "correct")}>Save correction</Button>
        </article>
      ))}
    </Card>
  ))
}
