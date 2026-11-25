import { useEffect, useMemo, useState } from "react"
import { Link, useParams, useSearchParams } from "react-router-dom"

import Badge from "../components/ui/Badge"
import Button from "../components/ui/Button"
import Card from "../components/ui/Card"
import Skeleton from "../components/ui/Skeleton"
import SkillGapPanel from "../components/SkillGapPanel"
import { createApplication, getMatchedJobs } from "../services/api"
import { formatScore, scoreBarWidth } from "../utils/scores"
import { safeExternalUrl } from "../utils/externalLinks"

function ScoreBar({ label, weight, value }) {
  const percent = formatScore(value)

  return (
    <div>
      <div className="flex items-baseline justify-between gap-2">
        <p className="text-sm font-medium text-ink-700">
          {label}
          <span className="ml-1 text-xs font-normal text-ink-500">
            ({weight} weight)
          </span>
        </p>
        <p className="text-sm font-semibold text-ink-900">{percent}</p>
      </div>
      <div className="mt-1.5 h-2 w-full rounded-full bg-ink-100">
        <div
          className="h-2 rounded-full bg-brand-600"
          style={{ width: scoreBarWidth(value) }}
        />
      </div>
    </div>
  )
}

function JobDetailPage() {
  const { externalId } = useParams()
  const [searchParams] = useSearchParams()
  const resumeId = searchParams.get("resume_id")

  const [matchState, setMatchState] = useState({
    loading: true,
    error: "",
    job: null,
    found: false,
  })
  const [retryKey, setRetryKey] = useState(0)
  const [applicationState, setApplicationState] = useState({ busy: false, error: "", message: "" })

  useEffect(() => {
    let active = true

    async function load() {
      if (!resumeId) {
        setMatchState({ loading: false, error: "", job: null, found: false })
        return
      }

      setMatchState({ loading: true, error: "", job: null, found: false })

      try {
        // A wider net so the linked job is present even if it
        // is no longer in the default top five.
        const data = await getMatchedJobs(resumeId, 20)
        if (!active) return

        const job =
          (data?.matches ?? []).find(
            (match) => match.external_id === externalId
          ) ?? null

        setMatchState({
          loading: false,
          error: "",
          job,
          found: Boolean(job),
        })
      } catch (err) {
        if (!active) return
        setMatchState({
          loading: false,
          error: err?.message || "Unable to load the job match.",
          job: null,
          found: false,
        })
      }
    }

    load()

    return () => {
      active = false
    }
  }, [resumeId, externalId, retryKey])

  const { loading, error, job, found } = matchState

  async function saveMatchedJob(action) {
    setApplicationState({ busy: true, error: "", message: "" })
    try {
      await createApplication({
        external_job_id: job.external_id,
        resume_id: Number(resumeId),
        action,
      })
      setApplicationState({
        busy: false,
        error: "",
        message: action === "save" ? "Job saved to your applications." : "Application submitted.",
      })
    } catch (requestError) {
      setApplicationState({
        busy: false,
        error: requestError?.message || "Unable to update this application.",
        message: "",
      })
    }
  }

  // A stable object identity so the skill-gap panel's
  // effect does not re-run on every match update. The
  // panel shows the verified job title from its own
  // response once it loads.
  const skillGapJob = useMemo(
    () => ({ external_id: externalId, title: "the selected job" }),
    [externalId]
  )

  if (!resumeId) {
    return (
      <div className="min-h-screen bg-canvas px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
        <div className="mx-auto max-w-3xl">
          <Card className="p-8 text-center">
            <h1 className="text-xl font-semibold text-ink-950">
              No resume selected
            </h1>
            <p className="mt-2 text-sm text-ink-600">
              Open a match from your dashboard to see its details.
            </p>
            <Link to="/dashboard">
              <Button variant="secondary" size="sm" className="mt-5">
                Go to your dashboard
              </Button>
            </Link>
          </Card>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-canvas px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
      <div className="mx-auto max-w-3xl">
        <Link
          to="/dashboard"
          className="inline-flex items-center text-sm font-medium text-brand-700 hover:text-brand-800"
        >
          ← Back to dashboard
        </Link>

        <header className="mb-8 mt-4">
          <p className="text-sm font-medium uppercase tracking-wide text-ink-500">
            CareerMatch AI
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-ink-950 sm:text-3xl">
            Job match details
          </h1>
        </header>

        {error && (
          <div
            role="alert"
            className="mb-6 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800"
          >
            {error}{" "}
            <Button
              variant="subtle"
              size="sm"
              className="ml-2"
              onClick={() => setRetryKey((value) => value + 1)}
            >
              Try again
            </Button>
          </div>
        )}

        {loading ? (
          <div className="space-y-4" aria-busy="true">
            <Skeleton className="h-32 w-full" />
            <Skeleton className="h-52 w-full" />
            <p role="status" className="sr-only">
              Loading job match details...
            </p>
          </div>
        ) : found && job ? (
          <>
            <Card className="p-4 sm:p-6">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <h2 className="text-2xl font-bold text-ink-950">
                    {job.title}
                  </h2>
                  <p className="mt-1 text-ink-600">
                    {job.company}
                    {job.location ? ` · ${job.location}` : ""}
                  </p>
                </div>
                {safeExternalUrl(job.url) ? (
                  <a
                    href={safeExternalUrl(job.url)}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-brand-700"
                  >
                    View job
                  </a>
                ) : (
                  <p className="text-sm text-ink-500">External listing link unavailable</p>
                )}
              </div>
            </Card>

            <Card className="mt-4 p-5">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <h2 className="font-semibold text-ink-950">Track this matched job</h2>
                  <Link className="mt-2 inline-block text-sm font-medium text-brand-700 underline" to={`/resume-ai?${new URLSearchParams({ resume_id: resumeId, external_job_id: job.external_id })}`}>Tailor my resume to this job</Link>
                  <p className="mt-1 text-sm text-ink-600">
                    Save it for later or record that you submitted an application.
                  </p>
                </div>
                <div className="flex gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    loading={applicationState.busy}
                    onClick={() => saveMatchedJob("save")}
                  >
                    Save job
                  </Button>
                  <Button
                    size="sm"
                    loading={applicationState.busy}
                    onClick={() => saveMatchedJob("apply")}
                  >
                    Mark as applied
                  </Button>
                </div>
              </div>
              {applicationState.error && (
                <p role="alert" className="mt-3 text-sm text-rose-700">{applicationState.error}</p>
              )}
              {applicationState.message && (
                <p role="status" className="mt-3 text-sm text-emerald-700">{applicationState.message}</p>
              )}
            </Card>

            <Card className="mt-4 p-4 sm:p-6">
              <h2 className="text-lg font-semibold text-ink-950">
                Why this job matches
              </h2>
              <p className="mt-1 text-sm leading-6 text-ink-600">
                The final match score combines semantic similarity (70%
                weight) and skill compatibility (30% weight).
              </p>

              <div className="mt-5 flex items-baseline justify-between gap-2">
                <p className="text-sm font-medium text-ink-700">
                  Overall match score
                </p>
                <p className="text-4xl font-bold text-brand-700">
                  {formatScore(job.hybrid_score)}
                </p>
              </div>

              <div className="mt-5 grid gap-4 sm:grid-cols-2">
                <ScoreBar
                  label="Semantic similarity"
                  weight="70%"
                  value={job.semantic_score}
                />
                <ScoreBar
                  label="Skill compatibility"
                  weight="30%"
                  value={job.skill_match}
                />
              </div>

              {Array.isArray(job.matched_skills) &&
              job.matched_skills.length > 0 ? (
                <div className="mt-5">
                  <p className="text-sm font-medium text-ink-700">
                    Skills your resume and this job share
                  </p>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {job.matched_skills.map((skill) => (
                      <Badge key={skill} tone="brand">
                        {skill}
                      </Badge>
                    ))}
                  </div>
                </div>
              ) : (
                <p className="mt-5 text-sm text-ink-600">
                  No skills from your resume appear in this job's requirements.
                </p>
              )}
            </Card>
          </>
        ) : (
          <Card className="p-6">
            <h2 className="text-lg font-semibold text-ink-950">
              Match score unavailable
            </h2>
            <p className="mt-1 text-sm leading-6 text-ink-600">
              This job was not among the top 20 matches for the selected
              resume, so its match score is unavailable. The skill-gap
              analysis below still reflects the job's requirements.
            </p>
          </Card>
        )}

        <div className="mt-6">
          <SkillGapPanel
            job={skillGapJob}
            resumeId={Number(resumeId)}
          />
        </div>
      </div>
    </div>
  )
}

export default JobDetailPage
