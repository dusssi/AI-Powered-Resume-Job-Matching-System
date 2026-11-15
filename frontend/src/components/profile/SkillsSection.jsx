import { useEffect, useRef, useState } from "react"
import { Link } from "react-router-dom"
import {
  confirmResumeSkills, createSkill, deleteSkill, getProfileResumes,
  getSkillSuggestions, updateSkill,
} from "../../services/profileService"
import { issuesToFieldErrors } from "../../utils/profileForms"
import { Field, FormErrors } from "./Fields"

function emptySkill(options) {
  return { name: "", category: options.skill_categories[0] ?? "technical", proficiency: "" }
}

function SkillsSection({ profile, options, busy, onMutate, onAuthError }) {
  const [form, setForm] = useState(() => emptySkill(options))
  const [editing, setEditing] = useState(null)
  const [errors, setErrors] = useState({})
  const [skillStatus, setSkillStatus] = useState("")
  const skillNameRef = useRef(null)

  const [resumes, setResumes] = useState([])
  const [resumesLoading, setResumesLoading] = useState(true)
  const [resumesError, setResumesError] = useState("")
  const [resumeId, setResumeId] = useState("")
  const [suggestions, setSuggestions] = useState([])
  const [suggestionsLoading, setSuggestionsLoading] = useState(false)
  const [suggestionsError, setSuggestionsError] = useState("")
  const [selected, setSelected] = useState([])
  const [confirmCategory, setConfirmCategory] = useState(options.skill_categories[0] ?? "technical")
  const [refreshKey, setRefreshKey] = useState(0)
  const skillKey = (profile?.skills ?? []).map(({ id, name }) => `${id}:${name}`).join("|")
  const profileExists = Boolean(profile)

  async function loadResumes() {
    setResumesLoading(true)
    setResumesError("")
    try {
      setResumes(await getProfileResumes())
    } catch (error) {
      if (error?.status === 401) onAuthError()
      else setResumesError(error.message || "Could not load your resumes.")
    } finally {
      setResumesLoading(false)
    }
  }

  useEffect(() => {
    let active = true
    async function initialResumes() {
      try {
        const rows = await getProfileResumes()
        if (active) setResumes(rows)
      } catch (error) {
        if (active) {
          if (error?.status === 401) onAuthError()
          else setResumesError(error.message || "Could not load your resumes.")
        }
      } finally {
        if (active) setResumesLoading(false)
      }
    }
    initialResumes()
    return () => { active = false }
  }, [onAuthError])

  useEffect(() => {
    if (!resumeId || !profileExists) return undefined
    let active = true
    async function loadSuggestions() {
      setSuggestionsLoading(true)
      setSuggestionsError("")
      try {
        const rows = await getSkillSuggestions(resumeId)
        if (active) {
          setSuggestions(rows)
          setSelected((previous) => previous.filter((name) => rows.some((skill) => skill.name === name)))
        }
      } catch (error) {
        if (active) {
          setSuggestions([])
          setSelected([])
          if (error?.status === 401) onAuthError()
          else setSuggestionsError(error.message || "Could not load suggestions.")
        }
      } finally {
        if (active) setSuggestionsLoading(false)
      }
    }
    loadSuggestions()
    return () => { active = false }
    // A saved skill can change the read-only suggestion list.
  }, [resumeId, profileExists, skillKey, refreshKey, onAuthError])

  function resetSkillForm() {
    setEditing(null)
    setForm(emptySkill(options))
    setErrors({})
    setSkillStatus("")
  }

  function changeSkill(name, value) {
    setForm((previous) => ({ ...previous, [name]: value }))
    setErrors((previous) => {
      const next = { ...previous }
      delete next[name]
      return next
    })
    setSkillStatus("")
  }

  async function submitSkill(event) {
    event.preventDefault()
    const body = {
      name: form.name.trim(),
      category: form.category,
      proficiency: form.proficiency || null,
    }
    const validation = {}
    if (!body.name) validation.name = "Enter a skill name."
    if (body.name.length > options.limits.skill_name_max) {
      validation.name = `Use at most ${options.limits.skill_name_max} characters.`
    }
    setErrors(validation)
    if (Object.keys(validation).length) return

    const patch = editing ? Object.fromEntries(Object.entries(body).filter(([key, value]) =>
      value !== (editing[key] ?? null))) : body
    if (editing && Object.keys(patch).length === 0) {
      setSkillStatus("No changes to save.")
      return
    }

    try {
      await onMutate(
        () => editing ? updateSkill(editing.id, patch) : createSkill(body),
        editing ? "Skill updated." : "Skill added.",
      )
      resetSkillForm()
    } catch (error) {
      if (error?.status === 409) setErrors({ name: error.message })
      else if (error?.status === 422) setErrors(issuesToFieldErrors(error.issues))
    }
  }

  async function removeSkill(skill) {
    if (!window.confirm(`Delete skill "${skill.name}"? This cannot be undone.`)) return
    try {
      await onMutate(() => deleteSkill(skill.id), "Skill deleted.")
      if (editing?.id === skill.id) resetSkillForm()
    } catch {
      // The page reports the error; do not remove the row locally.
    }
  }

  async function confirmSelected(event) {
    event.preventDefault()
    if (!selected.length || !resumeId) return
    if (!window.confirm(`Add ${selected.length} selected skill${selected.length === 1 ? "" : "s"} from this resume to your profile?`)) return

    try {
      await onMutate(
        () => confirmResumeSkills({
          resume_id: Number(resumeId), skills: selected, category: confirmCategory,
        }),
        `${selected.length} resume skill${selected.length === 1 ? "" : "s"} confirmed.`,
      )
      setSelected([])
      setRefreshKey((previous) => previous + 1)
    } catch (error) {
      if (error?.status === 400 || error?.status === 404 || error?.status === 422) {
        setSuggestionsError(error.message)
      }
    }
  }

  return (
    <section id="skills" aria-labelledby="skills-heading" className="scroll-mt-6 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-7">
      <div className="mb-6">
        <p className="text-xs font-bold uppercase tracking-widest text-teal-700">07 / What you can do</p>
        <h2 id="skills-heading" className="mt-1 text-2xl font-bold tracking-tight text-slate-950">Skills</h2>
        <p className="mt-2 text-sm leading-6 text-slate-600">Add your own skills or review suggestions from a resume. Suggestions are never saved automatically.</p>
      </div>

      <div className="grid gap-6 xl:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 sm:p-5">
          <h3 className="text-lg font-semibold text-slate-900">Your skills</h3>
          <p className="mt-1 text-sm text-slate-600">{profile?.skills?.length ?? 0} saved · up to 100</p>
          <form onSubmit={submitSkill} noValidate className="mt-5 space-y-4" aria-label={editing ? "Edit skill" : "Add skill"}>
            <fieldset disabled={busy} className="space-y-4">
              <Field id="skill-name" label="Skill name" required inputRef={skillNameRef}
                maxLength={options.limits.skill_name_max} value={form.name}
                error={errors.name} onChange={(event) => changeSkill("name", event.target.value)} />
              <div className="grid gap-4 sm:grid-cols-2">
                <Field id="skill-category" label="Category" type="select" required
                  options={options.skill_categories} value={form.category}
                  error={errors.category} onChange={(event) => changeSkill("category", event.target.value)} />
                <Field id="skill-proficiency" label="Proficiency" type="select"
                  options={options.skill_proficiencies} value={form.proficiency}
                  error={errors.proficiency} onChange={(event) => changeSkill("proficiency", event.target.value)} />
              </div>
              {editing?.source === "resume_confirmed" && (
                <p className="text-xs text-amber-800">Changing this skill's name will make it a candidate-entered skill. Other edits keep its resume source.</p>
              )}
              <FormErrors errors={errors} />
              {skillStatus && <p role="status" className="text-sm text-slate-600">{skillStatus}</p>}
              <div className="flex flex-wrap gap-2">
                <button type="submit" disabled={!editing && (profile?.skills?.length ?? 0) >= 100}
                  className="min-h-11 rounded-xl bg-teal-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-50">
                  {busy ? "Saving..." : editing ? "Save skill" : "Add skill"}
                </button>
                {editing && <button type="button" onClick={resetSkillForm}
                  className="rounded-xl px-4 py-2.5 text-sm font-medium text-slate-600 hover:bg-white">Cancel edit</button>}
              </div>
            </fieldset>
          </form>

          {(profile?.skills?.length ?? 0) === 0 ? (
            <p className="mt-5 text-sm text-slate-500">No skills saved yet. Add one above or confirm suggestions from a resume.</p>
          ) : (
            <ul className="mt-5 space-y-2">
              {profile.skills.map((skill) => (
                <li key={skill.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white p-3">
                  <div>
                    <p className="font-medium text-slate-900">{skill.name}</p>
                    <p className="text-xs text-slate-500">{skill.category.replaceAll("_", " ")}
                      {skill.proficiency && ` · ${skill.proficiency}`}
                      {` · ${skill.source === "resume_confirmed" ? "Confirmed from resume" : "Added by you"}`}
                    </p>
                  </div>
                  <div className="flex gap-2">
                    <button type="button" disabled={busy} onClick={() => {
                      setEditing(skill)
                      setForm({ name: skill.name, category: skill.category, proficiency: skill.proficiency ?? "" })
                      setErrors({})
                      setSkillStatus("")
                      skillNameRef.current?.focus()
                    }} aria-label={`Edit skill: ${skill.name}`}
                      className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50">Edit</button>
                    <button type="button" disabled={busy} onClick={() => removeSkill(skill)}
                      aria-label={`Delete skill: ${skill.name}`}
                      className="rounded-lg border border-red-200 px-2.5 py-1.5 text-xs font-medium text-red-700 hover:bg-red-50 disabled:opacity-50">Delete</button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-xl border border-teal-200 bg-teal-50/50 p-4 sm:p-5">
          <h3 className="text-lg font-semibold text-slate-900">From your resume</h3>
          <p className="mt-1 text-sm leading-6 text-slate-600">Choose a resume, select the skills that belong on your profile, then confirm them.</p>
          {resumesLoading ? <p role="status" className="mt-4 text-sm text-slate-600">Loading your resumes...</p> : (
            <>
              {resumesError && (
                <div role="alert" className="mt-4 text-sm text-red-700">
                  {resumesError} <button type="button" onClick={loadResumes} className="font-semibold underline">Retry</button>
                </div>
              )}
              {resumes.length === 0 && !resumesError ? (
                <p className="mt-4 text-sm text-slate-600">No resumes uploaded yet. <Link to="/upload-resume" className="font-semibold text-teal-800 underline">Upload a resume</Link> first.</p>
              ) : resumes.length > 0 && (
                <div className="mt-4">
                  <Field id="suggestion-resume" label="Select your resume" type="select" emptyLabel="Choose a resume"
                    options={resumes.map((resume) => ({
                      value: String(resume.resume_id), label: `${resume.filename} · #${resume.resume_id}`,
                    }))} value={resumeId}
                    onChange={(event) => {
                      setResumeId(event.target.value)
                      setSelected([])
                      setSuggestions([])
                      setSuggestionsError("")
                    }} />
                </div>
              )}
            </>
          )}
          {!profile && resumes.length > 0 && (
            <p className="mt-3 text-sm text-amber-800">Save your basics or add an entry to create a profile before requesting suggestions.</p>
          )}
          {profile && resumeId && (
            <div className="mt-5 border-t border-teal-200 pt-5">
              {suggestionsLoading ? <p role="status" className="text-sm text-slate-600">Loading suggestions...</p> : (
                <>
                  {suggestionsError && (
                    <div role="alert" className="text-sm text-red-700">
                      {suggestionsError} <button type="button" onClick={() => setRefreshKey((key) => key + 1)}
                        className="font-semibold underline">Retry suggestions</button>
                    </div>
                  )}
                  {!suggestionsError && suggestions.length === 0 && (
                    <p className="text-sm text-slate-600">No new skills to suggest from this resume.</p>
                  )}
                  {suggestions.length > 0 && (
                    <form onSubmit={confirmSelected} className="space-y-4">
                      <fieldset disabled={busy} className="space-y-4">
                        <legend className="text-sm font-semibold text-slate-900">Review suggestions</legend>
                        <p className="text-xs text-slate-600">Reading this list does not change your profile.</p>
                        <div className="max-h-56 space-y-2 overflow-y-auto pr-1">
                          {suggestions.map((skill) => (
                            <label key={skill.name} className="flex cursor-pointer items-center gap-3 rounded-lg border border-teal-100 bg-white px-3 py-2 text-sm text-slate-900">
                              <input type="checkbox" checked={selected.includes(skill.name)}
                                onChange={() => setSelected((previous) => previous.includes(skill.name)
                                  ? previous.filter((name) => name !== skill.name)
                                  : [...previous, skill.name])}
                                className="size-4 accent-teal-700" />
                              {skill.name}
                            </label>
                          ))}
                        </div>
                        <Field id="confirm-category" label="Category for new skills" type="select" required
                          options={options.skill_categories} value={confirmCategory}
                          onChange={(event) => setConfirmCategory(event.target.value)} />
                        <button type="submit" disabled={selected.length === 0}
                          className="w-full rounded-xl bg-slate-950 px-4 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50">
                          {busy ? "Confirming..." : `Confirm ${selected.length} selected skill${selected.length === 1 ? "" : "s"}`}
                        </button>
                      </fieldset>
                    </form>
                  )}
                </>
              )}
            </div>
          )}
        </div>
      </div>
    </section>
  )
}

export default SkillsSection
