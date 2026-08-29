import { useEffect, useState } from "react"
import { useSearchParams } from "react-router-dom"
import { getMatchedJobs, getResume } from "../services/api"


function CandidateDashboard() {
  const [searchParams] = useSearchParams()
  const resumeId = searchParams.get("resume_id")

  const [resume, setResume] = useState(null)
  const [jobs, setJobs] = useState([])
  const [searchQuery, setSearchQuery] = useState("")
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")

  useEffect(() => {
    async function loadDashboard() {
      if (!resumeId) {
        setError("No resume ID was provided.")
        setLoading(false)
        return
      }

      try {
        setLoading(true)
        setError("")

        const [resumeData, jobsData] = await Promise.all([
          getResume(resumeId),
          getMatchedJobs(resumeId, 5),
        ])

        setResume(resumeData)
        setJobs(jobsData.matches || [])
        setSearchQuery(jobsData.search_query || "")
      } catch (err) {
        console.error(err)
        setError(
          err.message || "Failed to load dashboard data."
        )
      } finally {
        setLoading(false)
      }
    }

    loadDashboard()
  }, [resumeId])


  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-gray-50 px-6">
        <div className="text-center">

          <div className="mx-auto h-10 w-10 animate-spin rounded-full border-4 border-gray-200 border-t-gray-900" />

          <h1 className="mt-6 text-2xl font-bold text-gray-900">
            Analyzing your resume
          </h1>

          <p className="mt-2 text-gray-500">
            Extracting skills and finding the best live jobs.
          </p>

        </div>
      </div>
    )
  }


  if (error) {
    return (
      <div className="min-h-screen bg-gray-50 px-6 py-12">
        <div className="mx-auto max-w-2xl rounded-2xl border border-red-100 bg-white p-8 shadow-sm">

          <p className="text-sm font-semibold uppercase tracking-wide text-red-600">
            Dashboard Error
          </p>

          <h1 className="mt-2 text-2xl font-bold text-gray-900">
            We couldn't load your dashboard
          </h1>

          <p className="mt-3 text-gray-600">
            {error}
          </p>

        </div>
      </div>
    )
  }


  return (
    <div className="min-h-screen bg-gray-50 px-6 py-10">
      <div className="mx-auto max-w-6xl">

        {/* Page Header */}
        <div className="mb-8">

          <p className="text-sm font-medium text-gray-500">
            Resume #{resumeId}
          </p>

          <h1 className="mt-1 text-4xl font-bold tracking-tight text-gray-950">
            Candidate Dashboard
          </h1>

          <p className="mt-2 text-gray-600">
            AI-powered resume analysis and live job matching.
          </p>

        </div>


        {/* Resume Analysis */}
        <section className="mb-10 rounded-2xl border border-gray-200 bg-white p-6 shadow-sm">

          <div className="flex flex-col justify-between gap-5 md:flex-row md:items-start">

            <div>
              <p className="text-sm font-semibold uppercase tracking-wide text-gray-500">
                Resume Analysis
              </p>

              <h2 className="mt-2 text-2xl font-bold text-gray-950">
                {resume?.filename || "Resume"}
              </h2>

              <p className="mt-2 text-sm text-gray-500">
                {resume?.extracted_characters?.toLocaleString() || 0}{" "}
                characters analyzed
              </p>
            </div>


            <div className="rounded-xl bg-gray-950 px-5 py-4 text-white">

              <p className="text-xs font-medium uppercase tracking-wide text-gray-400">
                Skills Detected
              </p>

              <p className="mt-1 text-3xl font-bold">
                {resume?.skills?.length || 0}
              </p>

            </div>

          </div>


          {/* Skills */}
          <div className="mt-7 border-t border-gray-100 pt-6">

            <p className="text-sm font-semibold text-gray-900">
              Detected Skills
            </p>

            <div className="mt-3 flex flex-wrap gap-2">

              {resume?.skills?.length > 0 ? (
                resume.skills.map((skill) => (
                  <span
                    key={skill}
                    className="rounded-full border border-gray-200 bg-gray-50 px-3 py-1.5 text-sm font-medium text-gray-700"
                  >
                    {skill}
                  </span>
                ))
              ) : (
                <span className="text-sm text-gray-500">
                  No technical skills detected.
                </span>
              )}

            </div>

          </div>

        </section>


        {/* Job Matching Header */}
        <div className="mb-6">

          <div className="flex flex-col justify-between gap-4 md:flex-row md:items-end">

            <div>
              <p className="text-sm font-medium text-gray-500">
                AI Job Matching
              </p>

              <h2 className="mt-1 text-3xl font-bold tracking-tight text-gray-950">
                Your Job Matches
              </h2>

              <p className="mt-2 text-gray-600">
                Live jobs ranked using semantic similarity and skill compatibility.
              </p>
            </div>


            <div className="rounded-xl border border-gray-200 bg-white px-5 py-3 shadow-sm">

              <p className="text-xs font-medium uppercase tracking-wide text-gray-500">
                Live Matches
              </p>

              <p className="mt-1 text-2xl font-bold text-gray-950">
                {jobs.length}
              </p>

            </div>

          </div>


          {searchQuery && (
            <div className="mt-5 flex flex-wrap items-center gap-2">

              <span className="text-sm text-gray-500">
                Search role:
              </span>

              <span className="rounded-full bg-gray-900 px-4 py-2 text-sm font-semibold text-white">
                {searchQuery}
              </span>

            </div>
          )}

        </div>


        {/* Jobs */}
        {jobs.length === 0 ? (

          <div className="rounded-2xl border border-gray-200 bg-white p-12 text-center shadow-sm">

            <h2 className="text-xl font-semibold text-gray-900">
              No matching jobs found
            </h2>

            <p className="mt-2 text-gray-500">
              Try uploading a resume with more relevant technical skills.
            </p>

          </div>

        ) : (

          <div className="grid gap-6 md:grid-cols-2">

            {jobs.map((job) => {

              const matchPercentage = Math.round(
                job.hybrid_score * 100
              )

              const semanticPercentage = Math.round(
                job.semantic_score * 100
              )

              const skillPercentage = Math.round(
                job.skill_match * 100
              )


              return (
                <article
                  key={job.external_id}
                  className="group rounded-2xl border border-gray-200 bg-white p-6 shadow-sm transition duration-200 hover:-translate-y-1 hover:shadow-lg"
                >

                  {/* Job Header */}
                  <div className="flex items-start justify-between gap-5">

                    <div className="min-w-0">

                      <h3 className="text-xl font-bold leading-tight text-gray-950">
                        {job.title}
                      </h3>

                      <p className="mt-2 font-medium text-gray-700">
                        {job.company || "Company not specified"}
                      </p>

                      <p className="mt-1 text-sm text-gray-500">
                        {job.location || "Location not specified"}
                      </p>

                    </div>


                    {/* Match */}
                    <div className="shrink-0 rounded-2xl bg-gray-950 px-4 py-3 text-center text-white">

                      <p className="text-2xl font-bold leading-none">
                        {matchPercentage}%
                      </p>

                      <p className="mt-1 text-xs text-gray-400">
                        Match
                      </p>

                    </div>

                  </div>


                  <div className="my-6 border-t border-gray-100" />


                  {/* Semantic Match */}
                  <div>

                    <div className="mb-2 flex items-center justify-between">

                      <span className="text-sm font-medium text-gray-600">
                        Semantic Match
                      </span>

                      <span className="text-sm font-bold text-gray-900">
                        {semanticPercentage}%
                      </span>

                    </div>

                    <div className="h-2 overflow-hidden rounded-full bg-gray-100">

                      <div
                        className="h-full rounded-full bg-gray-900 transition-all"
                        style={{
                          width: `${Math.min(
                            semanticPercentage,
                            100
                          )}%`,
                        }}
                      />

                    </div>

                  </div>


                  {/* Skill Match */}
                  <div className="mt-5">

                    <div className="mb-2 flex items-center justify-between">

                      <span className="text-sm font-medium text-gray-600">
                        Skill Match
                      </span>

                      <span className="text-sm font-bold text-gray-900">
                        {skillPercentage}%
                      </span>

                    </div>

                    <div className="h-2 overflow-hidden rounded-full bg-gray-100">

                      <div
                        className="h-full rounded-full bg-gray-500 transition-all"
                        style={{
                          width: `${Math.min(
                            skillPercentage,
                            100
                          )}%`,
                        }}
                      />

                    </div>

                  </div>


                  {/* Matched Skills */}
                  <div className="mt-6">

                    <p className="text-sm font-semibold text-gray-900">
                      Matched Skills
                    </p>

                    <div className="mt-3 flex flex-wrap gap-2">

                      {job.matched_skills?.length > 0 ? (

                        job.matched_skills.map((skill) => (
                          <span
                            key={skill}
                            className="rounded-full border border-gray-200 bg-gray-50 px-3 py-1.5 text-xs font-medium text-gray-700"
                          >
                            {skill}
                          </span>
                        ))

                      ) : (

                        <span className="text-sm text-gray-400">
                          No direct skills detected
                        </span>

                      )}

                    </div>

                  </div>


                  {/* View Job */}
                  <a
                    href={job.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="mt-6 block rounded-xl bg-gray-950 px-5 py-3 text-center text-sm font-semibold text-white transition hover:bg-gray-800"
                  >
                    View Job
                  </a>

                </article>
              )
            })}

          </div>

        )}

      </div>
    </div>
  )
}


export default CandidateDashboard