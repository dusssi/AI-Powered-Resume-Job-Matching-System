import { useState } from "react"
import { discoverCourses, saveCourse, savePath, learningResumes } from "../services/courseCatalogService"
import Button from "./ui/Button"
import Card from "./ui/Card"

const filters = {
  access_price: ["Course access", ["free", "paid", "mixed", "unknown"]],
  certificate_price: ["Certificate cost", ["free", "paid", "included", "none", "unknown"]],
  certification_type: ["Credential type", ["completion", "professional", "badge", "none", "unknown"]],
  difficulty: ["Difficulty", ["beginner", "intermediate", "advanced"]],
}

export default function LearningExplorer({ onSaved }) {
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [saving, setSaving] = useState(null)
  const [message, setMessage] = useState("")
  const [error, setError] = useState("")
  const [resumes, setResumes] = useState([])
  const [context] = useState(() => Object.fromEntries(new URLSearchParams(window.location.search)))
  async function loadResumes() {
    try { setResumes((await learningResumes()).resumes || []) }
    catch (err) { setError(err.message) }
  }
  async function search(event) {
    event.preventDefault()
    setBusy(true); setError(""); setMessage("")
    const form = Object.fromEntries(new FormData(event.currentTarget))
    const body = Object.fromEntries(Object.entries(form).filter(([, value]) => value.trim()))
    body.skills = (form.skills || "").split(",").map(s => s.trim()).filter(Boolean)
    if (body.max_duration_minutes) body.max_duration_minutes = Number(body.max_duration_minutes)
    if (body.resume_id) body.resume_id = Number(body.resume_id)
    try { setResult(await discoverCourses(body)) }
    catch (err) { setResult(null); setError(err.message) }
    finally { setBusy(false) }
  }
  async function save(course) {
    setSaving(course.key); setError(""); setMessage("")
    try { await saveCourse(course); onSaved(); setMessage(`Saved ${course.title} to your roadmap.`) }
    catch (err) { setError(err.message) }
    finally { setSaving(null) }
  }
  async function addPath(path) {
    setSaving(path.key); setError(""); setMessage("")
    try { await savePath(path.key); onSaved(); setMessage(`Saved ${path.title} learning path.`) }
    catch (err) { setError(err.message) }
    finally { setSaving(null) }
  }
  const inputClass = "mt-1 w-full rounded-lg border border-ink-200 bg-white p-2 text-ink-900 focus:outline-none focus:ring-2 focus:ring-blue-500"
  return <section aria-labelledby="discover-learning" className="mb-10">
    <Card className="p-5 sm:p-7">
      <h2 id="discover-learning" className="text-xl font-semibold">Build your learning roadmap</h2>
      <p className="mt-2 text-sm text-ink-600">Find official courses, practical projects and credentials. Your profile skills personalize the ranking. Course access and certificate costs are checked separately.</p>
      <form onSubmit={search} className="mt-5 grid gap-4 sm:grid-cols-2">
        <label>Target role<input name="target_role" className={inputClass} placeholder="Python developer" maxLength={200} /></label>
        <label>Learning interests<input name="skills" defaultValue={context.skills || ""} className={inputClass} placeholder="Python, AWS" /></label>
        <label className="sm:col-span-2">Target job description<textarea name="job_description" className={inputClass} rows={3} maxLength={20000} /></label>
        <div><label>Resume context<select name="resume_id" defaultValue={context.resume_id || ""} className={inputClass}><option value="">Profile skills only</option>{context.resume_id && !resumes.some(r => String(r.resume_id) === context.resume_id) && <option value={context.resume_id}>Resume from skill-gap analysis</option>}{resumes.map(r => <option key={r.resume_id} value={r.resume_id}>{r.filename}</option>)}</select></label><button type="button" className="mt-2 text-sm underline" onClick={loadResumes}>Load my uploaded resumes</button></div>
        {context.external_job_id && <input type="hidden" name="external_job_id" value={context.external_job_id} />}
        <label>Maximum duration (minutes)<input name="max_duration_minutes" type="number" min="1" max="100000" className={inputClass} /></label>
        {Object.entries(filters).map(([name, [label, values]]) => <div key={name}><label htmlFor={`learning-${name}`}>{label}</label><select id={`learning-${name}`} name={name} className={inputClass}><option value="">All</option>{values.map(v => <option key={v} value={v}>{v}</option>)}</select></div>)}
        <label>Provider<input name="provider" list="learning-providers" className={inputClass} placeholder="All providers" /><datalist id="learning-providers">{[...new Set(result?.recommendations?.map(r => r.provider) || [])].map(p => <option key={p} value={p} />)}</datalist></label>
        <label>Skill filter<input name="skill" className={inputClass} placeholder="Any skill" maxLength={80} /></label>
        <Button type="submit" disabled={busy}>{busy ? "Finding resources…" : "Find learning resources"}</Button>
      </form>
    </Card>
    {error && <p role="alert" className="mt-4 text-rose-700">{error}</p>}
    {message && <p role="status" className="mt-4 text-emerald-700">{message}</p>}
    {result && <div className="mt-5" aria-busy={busy}>
      <p role="status">{result.recommendations.length} resources found</p>
      {result.missing_skills.length > 0 && <p className="mt-2">Job skills absent from recorded evidence: {result.missing_skills.join(", ")}</p>}
      <p className="mt-2 text-sm text-ink-600">{result.methodology}</p>
      <div className="my-5 rounded-xl bg-slate-50 p-4">
        <h3 className="font-semibold">Career learning paths</h3>
        <p className="text-sm text-ink-600">CareerMatch curated sequences. Save the resources, then track each step in your roadmap.</p>
        <div className="mt-3 grid gap-4 lg:grid-cols-3">{result.paths.map(path => <div key={path.key} className="rounded-lg border border-ink-200 bg-white p-4"><h4 className="font-semibold">{path.title}</h4><ol className="my-3 list-decimal space-y-2 pl-5 text-sm">{path.steps?.map(step => <li key={step.key}><a className="underline" href={step.url} target="_blank" rel="noopener noreferrer">{step.title}</a></li>)}</ol><Button variant="secondary" disabled={saving !== null} onClick={() => addPath(path)}>Save {path.title} path ({path.resource_keys.length} steps)</Button></div>)}</div>
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        {result.recommendations.map(course => <Card key={course.key} className="p-5 transition-shadow motion-reduce:transition-none hover:shadow-lg">
          <p className="text-sm text-ink-600">{course.provider} · {course.type.replaceAll("_", " ")}</p>
          <h3 className="mt-2 text-lg font-semibold"><a href={course.url} target="_blank" rel="noopener noreferrer" className="underline decoration-blue-300 underline-offset-4">{course.title}</a></h3>
          <p className="mt-2 text-sm">{course.skills.join(" · ")} · {course.difficulty} (editorial)</p>
          <dl className="my-3 grid grid-cols-2 gap-2 text-sm">
            <dt>Course / exam access</dt><dd>{course.access_price}</dd>
            <dt>Certificate cost</dt><dd>{course.certificate_price}</dd>
            <dt>Credential</dt><dd>{course.certification_type}</dd>
            <dt>Learning duration</dt><dd>{course.duration_minutes ? `${course.duration_minutes} minutes` : "Not verified"}</dd>
          </dl>
          <p className="text-sm text-ink-600">{course.pricing_note}</p>
          <p className="mt-3 text-sm">{course.relevance}</p>
          <p className="my-3 text-xs text-ink-600">Reviewed {course.verified_on}. <a className="underline" href={course.access_evidence_url} target="_blank" rel="noopener noreferrer">Access terms</a> · <a className="underline" href={course.certificate_evidence_url} target="_blank" rel="noopener noreferrer">Certificate terms</a>. Verify current availability before enrolling.</p>
          <Button variant="secondary" disabled={saving !== null} onClick={() => save(course)}>{saving === course.key ? "Saving…" : "Save to roadmap"}</Button>
        </Card>)}
      </div>
    </div>}
  </section>
}
