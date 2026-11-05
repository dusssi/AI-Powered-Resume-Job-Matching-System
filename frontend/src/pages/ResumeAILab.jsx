import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import { getMyResumes, getResumeReview } from "../services/api"

function ResumeAILab() {
  const [resumes, setResumes] = useState([])
  const [selectedId, setSelectedId] = useState("")
  const [review, setReview] = useState(null)
  const [loading, setLoading] = useState(true)
  const [reviewLoading, setReviewLoading] = useState(false)
  const [error, setError] = useState("")

  useEffect(() => {
    let active = true
    getMyResumes()
      .then((data) => {
        if (!active) return
        const items = data.resumes || []
        setResumes(items)
        if (items.length) setSelectedId(String(items[0].resume_id))
      })
      .catch((err) => { if (active) setError(err.message || "Could not load your resumes.") })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  useEffect(() => {
    if (!selectedId) { setReview(null); return undefined }
    let active = true
    setReviewLoading(true)
    setError("")
    getResumeReview(selectedId)
      .then((data) => { if (active) setReview(data) })
      .catch((err) => { if (active) { setReview(null); setError(err.message || "Could not load this resume.") } })
      .finally(() => { if (active) setReviewLoading(false) })
    return () => { active = false }
  }, [selectedId])

  return (
    <main className="min-h-[calc(100vh-64px)] bg-canvas px-4 py-8 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-6xl">
        <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-brand-700">CareerMatch AI · Resume workspace</p>
            <h1 className="mt-2 text-3xl font-bold tracking-tight text-ink-950 sm:text-4xl">Resume AI Lab</h1>
            <p className="mt-2 max-w-2xl text-ink-600">Start with the facts extracted from your original resume. Review the source before any tailoring or rewriting happens.</p>
          </div>
          <Link to="/upload-resume" className="inline-flex min-h-11 items-center rounded-full bg-brand-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-brand-800">Upload another resume</Link>
        </div>

        <section className="rounded-2xl border border-ink-200 bg-white p-5 shadow-sm sm:p-7">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h2 className="text-lg font-semibold text-ink-950">Choose a source resume</h2>
              <p className="mt-1 text-sm text-ink-600">Only resumes belonging to your signed-in account are available.</p>
            </div>
            <label className="text-sm font-medium text-ink-700">
              Resume
              <select value={selectedId} onChange={(event) => setSelectedId(event.target.value)} disabled={loading || resumes.length === 0} className="mt-1 block min-w-64 rounded-xl border border-ink-200 bg-white px-3 py-2.5 text-sm">
                {resumes.length === 0 && <option value="">No resumes uploaded</option>}
                {resumes.map((item) => <option key={item.resume_id} value={String(item.resume_id)}>{item.filename}</option>)}
              </select>
            </label>
          </div>

          {loading && <p role="status" className="mt-8 text-sm text-ink-600">Loading your resume library…</p>}
          {error && <div role="alert" className="mt-6 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}</div>}
          {!loading && !error && resumes.length === 0 && <div className="mt-8 rounded-xl border border-dashed border-ink-300 bg-canvas p-8 text-center"><h3 className="font-semibold text-ink-950">Your library is empty</h3><p className="mt-2 text-sm text-ink-600">Upload a PDF resume to begin source review.</p></div>}

          {reviewLoading && <p role="status" className="mt-8 text-sm text-ink-600">Loading extracted source…</p>}
          {review && !reviewLoading && (
            <div className="mt-8 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(280px,0.7fr)]">
              <section className="min-w-0">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-base font-semibold text-ink-950">Extracted source text</h3>
                  <span className="rounded-full bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-800">Original source · read only</span>
                </div>
                <pre className="mt-3 max-h-[620px] overflow-auto whitespace-pre-wrap break-words rounded-xl border border-ink-200 bg-canvas p-4 text-sm leading-6 text-ink-800">{review.extracted_text}</pre>
              </section>
              <aside className="space-y-5">
                <section className="rounded-xl border border-ink-200 p-4">
                  <h3 className="font-semibold text-ink-950">Detected skills</h3>
                  <p className="mt-1 text-xs text-ink-500">These are parser outputs, not independently verified claims.</p>
                  <div className="mt-3 flex flex-wrap gap-2">
                    {(review.skills || []).length ? review.skills.map((skill) => <span key={skill} className="rounded-full border border-ink-200 bg-white px-3 py-1.5 text-sm text-ink-800">{skill}</span>) : <p className="text-sm text-ink-600">No skills were detected.</p>}
                  </div>
                </section>
                <section className="rounded-xl border border-amber-200 bg-amber-50 p-4">
                  <h3 className="font-semibold text-amber-950">Before tailoring</h3>
                  <ul className="mt-2 list-disc space-y-2 pl-5 text-sm leading-5 text-amber-900">
                    <li>Check names, dates, education and employment details against your original document.</li>
                    <li>Confirm that each detected skill genuinely reflects your experience.</li>
                    <li>Do not treat parser output as proof of proficiency.</li>
                  </ul>
                </section>
                <p className="text-xs leading-5 text-ink-500">This first increment is source review only. It does not generate, modify, save or export a resume. Your uploaded source remains unchanged.</p>
              </aside>
            </div>
          )}
        </section>
      </div>
    </main>
  )
}

export default ResumeAILab
