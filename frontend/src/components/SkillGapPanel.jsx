import { useEffect, useState } from "react"
import { saveLearningItem } from "../services/learningProgressService"
import {
  getLearningRecommendations,
  getSkillGap,
  getSkillGapHistory,
} from "../services/skillGapService"


const RESOURCE_TYPE_LABELS = {
  documentation: "Official documentation",
  course: "First-party course",
  tutorial: "Tutorial",
}


function SkillChip({ children }) {
  return (
    <span className="rounded-full border border-gray-200 bg-gray-50 px-3 py-1.5 text-xs font-medium text-gray-700">
      {children}
    </span>
  )
}


function SkillGapPanel({ job, resumeId }) {
  const [gapState, setGapState] = useState({ loading: true, error: "", gap: null })
  const [recsState, setRecsState] = useState({ loading: false, error: "", items: null })
  const [savedSkills, setSavedSkills] = useState([])
  const [saveFeedback, setSaveFeedback] = useState(null)
  const [retryKey, setRetryKey] = useState(0)
  const [recsRetryKey, setRecsRetryKey] = useState(0)
  const [historyState, setHistoryState] = useState({ open: false, loading: false, error: "", items: [] })

  // The dashboard's toggle button points aria-controls at this id.
  const panelId = `skill-gap-panel-${job.external_id}`


  // Load the gap analysis for the selected job (and only that job).
  useEffect(() => {
    let active = true
    const controller = new AbortController()

    async function load() {
      setGapState({ loading: true, error: "", gap: null })
      setRecsState({ loading: false, error: "", items: null })
      setSavedSkills([])
      setSaveFeedback(null)

      try {
        const data = await getSkillGap(resumeId, job.external_id, { signal: controller.signal })
        if (!active) return
        // Batched with the gap state so the recommendations section
        // never renders before its loading flag is set.
        setRecsState({
          loading: data?.status === "ok" && Boolean(data?.missing_skills?.length),
          error: "",
          items: null,
        })
        setGapState({ loading: false, error: "", gap: data })
      } catch (error) {
        if (!active || error?.name === "AbortError") return
        setGapState({
          loading: false,
          error: error?.message || "Unable to load the skill gap analysis.",
          gap: null,
        })
      }
    }

    load()
    return () => {
      active = false
      controller.abort()
    }
  }, [retryKey, resumeId, job.external_id])


  // Once the gap is known and there are missing skills, load
  // recommendations for exactly those skills.
  useEffect(() => {
    const gap = gapState.gap
    if (!gap || gap.status !== "ok" || !gap.missing_skills?.length) return undefined

    let active = true
    const controller = new AbortController()

    async function loadRecs() {
      setRecsState({ loading: true, error: "", items: null })

      try {
        const data = await getLearningRecommendations(gap.missing_skills, { signal: controller.signal })
        if (!active) return
        setRecsState({ loading: false, error: "", items: data?.recommendations ?? [] })
      } catch (error) {
        if (!active || error?.name === "AbortError") return
        setRecsState({
          loading: false,
          error: error?.message || "Unable to load learning recommendations.",
          items: null,
        })
      }
    }

    loadRecs()
    return () => {
      active = false
      controller.abort()
    }
  }, [gapState.gap, recsRetryKey])


  function retry() {
    setRetryKey((current) => current + 1)
  }

  async function handleSave(rec) {
    setSaveFeedback(null)

    try {
      await saveLearningItem(rec.skill)
      setSavedSkills((current) =>
        current.includes(rec.skill)
          ? current
          : [...current, rec.skill]
      )
      setSaveFeedback({
        type: "notice",
        message: `Saved "${rec.skill}" to My Learning.`,
      })
    } catch (error) {
      setSaveFeedback({
        type: "error",
        message:
          error?.message || "Could not save this resource.",
      })
    }
  }

  async function toggleHistory() {
    if (historyState.open) {
      setHistoryState((current) => ({ ...current, open: false }))
      return
    }
    setHistoryState({ open: true, loading: true, error: "", items: [] })
    try {
      const items = await getSkillGapHistory(resumeId)
      setHistoryState({ open: true, loading: false, error: "", items: Array.isArray(items) ? items : [] })
    } catch (error) {
      setHistoryState({ open: true, loading: false, error: error?.message || "Unable to load saved analyses.", items: [] })
    }
  }


  if (gapState.loading) {
    return (
      <div
        id={panelId}
        role="status"
        aria-label={`Analyzing skills for ${job.title || "this job"}`}
        className="rounded-xl border border-gray-200 bg-white p-5"
      >
        <div className="flex items-center gap-3 text-gray-600">
          <span
            aria-hidden="true"
            className="h-5 w-5 animate-spin rounded-full border-4 border-gray-200 border-t-gray-900"
          />
          <span className="text-sm font-medium">Analyzing skills against your profile...</span>
        </div>
      </div>
    )
  }


  if (gapState.error) {
    return (
      <div
        id={panelId}
        role="alert"
        aria-label={`Skill gap analysis failed for ${job.title || "this job"}`}
        className="rounded-xl border border-red-100 bg-red-50 p-5"
      >
        <p className="text-sm font-semibold text-red-800">We couldn't analyze the skill gap.</p>
        <p className="mt-1 text-sm text-red-700">{gapState.error}</p>
        <button
          type="button"
          onClick={retry}
          className="mt-3 rounded-lg bg-red-800 px-4 py-2 text-sm font-semibold text-white hover:bg-red-900"
        >
          Try again
        </button>
      </div>
    )
  }

  const gap = gapState.gap

  if (!gap) return null

  if (gap.status === "job_unavailable") {
    return (
      <div
        id={panelId}
        role="status"
        aria-label={`Job requirements unavailable for ${job.title || "this job"}`}
        className="rounded-xl border border-amber-200 bg-amber-50 p-5"
      >
        <p className="text-sm font-semibold text-amber-900">Job requirements unavailable</p>
        <p className="mt-1 text-sm leading-6 text-amber-800">{gap.summary}</p>
        <button
          type="button"
          onClick={retry}
          className="mt-3 rounded-lg bg-amber-900 px-4 py-2 text-sm font-semibold text-white hover:bg-amber-950"
        >
          Try again
        </button>
      </div>
    )
  }

  return (
    <div
      id={panelId}
      role="region"
      aria-label={`Skill gap analysis for ${
        gap.job?.title || job.title || "this job"
      }`}
      className="space-y-4 rounded-xl border border-gray-200 bg-white p-5"
    >
      {/* Transparent comparison method */}
      {gap.methodology && (
        <p className="rounded-lg bg-gray-50 p-3 text-xs leading-5 text-gray-500">
          {gap.methodology}
        </p>
      )}
      {gap.analysis_id && (
        <p role="status" className="text-xs text-emerald-800">
          Saved to your skill-gap history{gap.analyzed_at ? ` on ${new Date(gap.analyzed_at).toLocaleString()}` : ""}.
        </p>
      )}
      <button type="button" onClick={toggleHistory} className="text-sm font-semibold text-gray-800 underline">
        {historyState.open ? "Hide saved analyses" : "View saved analyses"}
      </button>
      {historyState.open && (
        <section aria-label="Saved skill-gap analyses" className="rounded-lg border border-gray-100 bg-gray-50 p-3">
          {historyState.loading ? <p role="status" className="text-sm text-gray-600">Loading saved analyses...</p> : null}
          {historyState.error ? <p role="alert" className="text-sm text-red-700">{historyState.error}</p> : null}
          {!historyState.loading && !historyState.error && historyState.items.length === 0 ? (
            <p role="status" className="text-sm text-gray-600">No saved analyses for this resume yet.</p>
          ) : null}
          {historyState.items.length > 0 && (
            <ul className="space-y-2">
              {historyState.items.map((item) => (
                <li key={item.analysis_id} className="text-sm">
                  <span className="font-medium">{item.job?.title || item.requested_external_id}</span>
                  <span className="ml-2 text-gray-600">{item.missing_skills?.length || 0} missing; {item.underrepresented_skills?.length || 0} underrepresented</span>
                  {item.analyzed_at ? <time className="ml-2 text-xs text-gray-500" dateTime={item.analyzed_at}>{new Date(item.analyzed_at).toLocaleDateString()}</time> : null}
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      {gap.status === "no_requirements" ? (
        <p role="status" className="text-sm leading-6 text-gray-600">
          {gap.summary}
        </p>
      ) : (
        <>
          {/* Matched skills */}
          <div>
            <h3 className="text-sm font-semibold text-gray-900">
              Matched skills
              <span className="ml-2 font-normal text-gray-400">
                {gap.matched_skills.length} of {gap.job_skill_count} detected job skills
              </span>
            </h3>
            <div className="mt-2 flex flex-wrap gap-2">
              {gap.matched_skills.length > 0 ? (
                gap.matched_skills.map((skill) => <SkillChip key={skill}>{skill}</SkillChip>)
              ) : (
                <span className="text-sm text-gray-400">No overlap with your profile skills</span>
              )}
            </div>
          </div>

          {/* Missing skills */}
          <div>
            <h3 className="text-sm font-semibold text-gray-900">Missing skills</h3>
            <p className="mt-1 text-xs text-gray-600">Not detected in the selected resume or confirmed profile does not mean you do not have the skill.</p>
            <div className="mt-2 flex flex-wrap gap-2">
              {gap.missing_skills.length > 0 ? (
                gap.missing_skills.map((skill) => (
                  <span
                    key={skill}
                    className="rounded-full border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-900"
                  >
                    {skill}
                  </span>
                ))
              ) : (
                <span className="text-sm text-gray-500">
                  No missing skills — every detected job skill is already on your profile.
                </span>
              )}
            </div>
          </div>

          {gap.underrepresented_skills?.length > 0 && (
            <div aria-label="Skills marked beginner">
              <h3 className="text-sm font-semibold text-gray-900">Matched skills marked beginner</h3>
              <p className="mt-1 text-xs text-gray-600">These skills are matched, with beginner proficiency explicitly recorded in your profile.</p>
              <div className="mt-2 flex flex-wrap gap-2">
                {gap.underrepresented_skills.map((skill) => <SkillChip key={skill}>{skill}</SkillChip>)}
              </div>
            </div>
          )}

          {gap.skill_assessments?.length > 0 && (
            <section aria-label="Job requirement priorities">
              <h3 className="text-sm font-semibold text-gray-900">Job requirement priority signals</h3>
              <p className="mt-1 text-xs text-gray-600">{gap.priority_methodology}</p>
              <ul className="mt-2 space-y-2">
                {gap.skill_assessments.filter((item) => item.status !== "matched").map((item) => (
                  <li key={item.skill} className="rounded-lg border border-gray-100 p-3 text-sm">
                    <span className="font-semibold">{item.skill}</span>
                    <span className="ml-2 rounded-full bg-gray-100 px-2 py-1 text-xs">{item.priority} priority</span>
                    <span className="ml-2 text-xs text-gray-600">{item.status === "underrepresented" ? "Beginner proficiency recorded" : "Not detected in candidate evidence"}</span>
                    <p className="mt-1 text-xs text-gray-600">{item.priority_reason}</p>
                    {item.job_evidence ? <blockquote className="mt-1 border-l-2 border-gray-200 pl-2 text-xs text-gray-500">{item.job_evidence}</blockquote> : null}
                  </li>
                ))}
              </ul>
            </section>
          )}

          {gap.candidate_skill_count === 0 && (
            <p role="note" className="rounded-lg bg-gray-50 p-3 text-xs leading-5 text-gray-600">
              {gap.summary}{" "}
              <a href="/profile" className="font-semibold text-gray-900 underline">
                Add skills in your profile
              </a>
              .
            </p>
          )}

          {/* Learning recommendations for the missing skills */}
          {gap.missing_skills.length > 0 && (
            <div>
              <h3 className="text-sm font-semibold text-gray-900">Learning recommendations</h3>

            {saveFeedback?.type === "notice" && (
              <p role="status" className="mt-2 text-sm text-emerald-700">
                {saveFeedback.message}
              </p>
            )}
            {saveFeedback?.type === "error" && (
              <p role="alert" className="mt-2 text-sm text-red-700">
                {saveFeedback.message}
              </p>
            )}

              {recsState.loading ? (
                <p role="status" className="mt-2 text-sm text-gray-500">
                  Loading recommendations...
                </p>
              ) : recsState.error ? (
                <p role="alert" className="mt-2 text-sm text-red-700">
                  {recsState.error}{" "}
                  <button
                    type="button"
                    onClick={() => setRecsRetryKey((current) => current + 1)}
                    className="font-semibold underline"
                  >
                    Retry recommendations
                  </button>
                </p>
              ) : (
                <ul className="mt-2 space-y-3">
                  {(recsState.items ?? []).map((rec) => (
                    <li key={rec.normalized_skill} className="rounded-lg border border-gray-100 bg-gray-50/60 p-3">
                      <p className="text-sm font-semibold text-gray-900">{rec.skill}</p>
                      {rec.resource ? (
                        <>
                          <a
                            href={rec.resource.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="mt-1 inline-block text-sm font-medium text-gray-950 underline hover:text-gray-700"
                          >
                            {rec.resource.title}
                          </a>
                          <p className="mt-0.5 text-xs text-gray-500">
                            {rec.resource.provider} ·{" "}
                            {RESOURCE_TYPE_LABELS[rec.resource.type] || rec.resource.type}
                          </p>
                          <p className="mt-1 text-sm leading-5 text-gray-600">
                            {rec.resource.relevance}
                          </p>
                          {savedSkills.includes(rec.skill) ? (
                            <span className="mt-2 inline-block rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-800">
                              Saved to My Learning
                            </span>
                          ) : (
                            <button
                              type="button"
                              onClick={() => handleSave(rec)}
                              className="mt-2 rounded-lg border border-gray-300 px-3 py-1.5 text-xs font-semibold text-gray-900 transition hover:border-gray-900 hover:bg-gray-50"
                            >
                              Save to My Learning
                            </button>
                          )}
                        </>
                      ) : (
                        <>
                          <p className="mt-1 text-sm text-gray-600">
                            No verified learning resource is available for this skill yet.
                          </p>
                          {rec.suggestion && (
                            <p className="mt-1 text-sm leading-5 text-gray-500">{rec.suggestion}</p>
                          )}
                        </>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </>
      )}
    </div>
  )
}


export default SkillGapPanel
