import { useEffect, useState } from "react"
import { analyzeResumeATS, getMyResumes } from "../services/api"

function ATSAnalysis() {
  const [resumes, setResumes] = useState([])
  const [resumeId, setResumeId] = useState("")
  const [resumeText, setResumeText] = useState("")
  const [jobDescription, setJobDescription] = useState("")
  const [loadingResumes, setLoadingResumes] = useState(true)
  const [analyzing, setAnalyzing] = useState(false)
  const [error, setError] = useState("")
  const [result, setResult] = useState(null)

  useEffect(() => {
    let active = true
    getMyResumes()
      .then((data) => {
        if (!active) return
        const items = data.resumes || []
        setResumes(items)
        if (items.length) setResumeId(String(items[0].resume_id))
      })
      .catch((err) => {
        if (active) setError(err.message || "Could not load your resumes.")
      })
      .finally(() => {
        if (active) setLoadingResumes(false)
      })
    return () => { active = false }
  }, [])

  async function handleSubmit(event) {
    event.preventDefault()
    setError("")
    setResult(null)
    setAnalyzing(true)
    try {
      const analysis = await analyzeResumeATS({
        resumeId: resumeId || undefined,
        resumeText: resumeId ? undefined : resumeText,
        jobDescription,
      })
      setResult(analysis)
    } catch (err) {
      setError(err.message || "ATS analysis failed.")
    } finally {
      setAnalyzing(false)
    }
  }

  const canAnalyze = Boolean(jobDescription.trim() && (resumeId || resumeText.trim()))

  return (
    <main className="min-h-[calc(100vh-64px)] bg-canvas px-4 py-8 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-6xl">
        <header className="mb-8">
          <p className="text-sm font-semibold uppercase tracking-wide text-brand-700">CareerMatch AI · Resume tools</p>
          <h1 className="mt-2 text-3xl font-bold tracking-tight text-ink-950">ATS Analysis</h1>
          <p className="mt-2 max-w-3xl text-ink-600">Compare extracted resume text with a pasted job description using disclosed, deterministic text checks. This is not an employer ATS score or hiring prediction.</p>
        </header>

        <form onSubmit={handleSubmit} className="space-y-5 rounded-2xl border border-ink-200 bg-white p-5 shadow-sm sm:p-7">
          <fieldset>
            <legend className="font-semibold text-ink-950">Resume source</legend>
            <label className="mt-3 block text-sm font-medium text-ink-700">
              Existing uploaded resume
              <select value={resumeId} onChange={(event) => setResumeId(event.target.value)} disabled={loadingResumes || resumes.length === 0} className="mt-1 block w-full rounded-xl border border-ink-200 bg-white px-3 py-2.5">
                <option value="">Paste resume text instead</option>
                {resumes.map((resume) => <option key={resume.resume_id} value={String(resume.resume_id)}>{resume.filename}</option>)}
              </select>
            </label>
            {!resumeId && <label className="mt-4 block text-sm font-medium text-ink-700">
              Resume text
              <textarea value={resumeText} onChange={(event) => setResumeText(event.target.value)} maxLength={1_000_000} rows={8} className="mt-1 block w-full rounded-xl border border-ink-200 px-3 py-2.5" placeholder="Paste text from your resume..." />
            </label>}
            {!loadingResumes && resumes.length === 0 && <p className="mt-2 text-sm text-ink-600">No uploaded resumes. Paste resume text to continue or upload a PDF/DOCX first.</p>}
          </fieldset>

          <label className="block text-sm font-medium text-ink-700">
            Job description
            <textarea value={jobDescription} onChange={(event) => setJobDescription(event.target.value)} minLength={30} maxLength={20_000} rows={8} className="mt-1 block w-full rounded-xl border border-ink-200 px-3 py-2.5" placeholder="Paste the complete job description..." />
          </label>

          {error && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}</p>}
          <button type="submit" disabled={!canAnalyze || analyzing} className="min-h-11 rounded-xl bg-brand-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-brand-800 disabled:cursor-not-allowed disabled:opacity-50">{analyzing ? "Analyzing..." : "Analyze match"}</button>
        </form>

        {analyzing && <p role="status" className="mt-6 text-sm text-ink-600">Comparing resume text and job requirements...</p>}
        {result && (
          <section aria-label="ATS analysis results" className="mt-7 space-y-5 rounded-2xl border border-ink-200 bg-white p-5 shadow-sm sm:p-7">
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div><p className="text-sm font-semibold text-brand-700">Deterministic text comparison</p><h2 className="mt-1 text-2xl font-bold text-ink-950">Analysis results</h2></div>
              <p className="text-4xl font-bold text-brand-800">{result.overall_score}<span className="text-base font-medium text-ink-500"> / 100</span></p>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              {Object.entries(result.dimensions).map(([name, dimension]) => (
                <article key={name} className="rounded-xl border border-ink-200 p-4">
                  <h3 className="font-semibold capitalize text-ink-950">{name.replaceAll("_", " ")}</h3>
                  <p className="mt-1 text-lg font-bold text-brand-800">{dimension.score == null ? "Not scored" : `${dimension.score}%`} <span className="text-xs font-medium text-ink-500">weight {dimension.weight}%</span></p>
                  {dimension.missing?.length > 0 && <p className="mt-2 text-sm text-ink-700"><strong>Not found:</strong> {dimension.missing.join(", ")}</p>}
                  {dimension.missing?.length === 0 && <p className="mt-2 text-sm text-ink-600">No missing items detected by this check.</p>}
                </article>
              ))}
            </div>
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-4">
              <h3 className="font-semibold text-amber-950">Method and limitations</h3>
              <p className="mt-2 text-sm leading-6 text-amber-900">{result.methodology.limitations}</p>
              <p className="mt-2 text-sm leading-6 text-amber-900">{result.methodology.weight_normalization}</p>
              <p className="mt-2 text-xs text-amber-900">Recommendations are prompts to review only. Never add a keyword unless it reflects your real experience.</p>
            </div>
          </section>
        )}
      </div>
    </main>
  )
}

export default ATSAnalysis
