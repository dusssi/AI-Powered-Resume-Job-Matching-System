import { useEffect, useState } from "react"
import { Link, useSearchParams } from "react-router-dom"

import CandidateDirectoryCard from "../../components/recruiter/CandidateDirectoryCard"
import CandidateFilters from "../../components/recruiter/CandidateFilters"
import Badge from "../../components/ui/Badge"
import Button from "../../components/ui/Button"
import Card from "../../components/ui/Card"
import Field from "../../components/ui/Field"
import Select from "../../components/ui/Select"
import Skeleton from "../../components/ui/Skeleton"
import { jobLocation } from "../../utils/recruiter"
import {
  listJobPostings,
  searchCandidates,
} from "../../services/recruiterService"

function RecruiterCandidateDirectory() {
  const [searchParams] = useSearchParams()

  const [postings, setPostings] = useState(null)
  const [postingsLoading, setPostingsLoading] = useState(true)
  const [postingsError, setPostingsError] = useState("")
  const [postingsRetryKey, setPostingsRetryKey] = useState(0)
  const [selectedJobId, setSelectedJobId] = useState("")

  const [candidates, setCandidates] = useState(null)
  const [candidatesLoading, setCandidatesLoading] = useState(true)
  const [candidatesError, setCandidatesError] = useState("")
  const [filters, setFilters] = useState({})
  const [searchRetryKey, setSearchRetryKey] = useState(0)

  useEffect(() => {
    let active = true
    const controller = new AbortController()

    async function loadPostings() {
      try {
        const data = await listJobPostings({ signal: controller.signal })
        if (!active) return
        const items = Array.isArray(data) ? data : []
        setPostings(items)
        setPostingsError("")

        const requested = Number(searchParams.get("job_id"))
        const fromQuery = items.find((job) => job.id === requested)
        const fallback = items.find((job) => job.is_active) ?? items[0] ?? null

        setSelectedJobId((current) => {
          const stillExists = items.some((job) => String(job.id) === current)
          if (stillExists) return current
          return fromQuery ? String(fromQuery.id) : fallback ? String(fallback.id) : ""
        })
      } catch (error) {
        if (!active || error?.name === "AbortError") return
        setPostings(null)
        setPostingsError(error?.message || "Unable to load your job postings.")
      } finally {
        if (active) setPostingsLoading(false)
      }
    }

    loadPostings()

    return () => {
      active = false
      controller.abort()
    }
  }, [postingsRetryKey, searchParams])

  useEffect(() => {
    // Candidate discovery is eligible only inside an owned posting.
    if (postingsLoading) return undefined

    const hasOwnedPosting = (postings ?? []).some(
      (job) => String(job.id) === selectedJobId,
    )
    if (!hasOwnedPosting) return undefined

    let active = true
    const controller = new AbortController()

    async function loadCandidates() {
      try {
        const data = await searchCandidates(filters, {
          signal: controller.signal,
          jobId: selectedJobId || undefined,
        })
        if (!active) return
        setCandidates(Array.isArray(data) ? data : [])
        setCandidatesError("")
      } catch (error) {
        if (!active || error?.name === "AbortError") return
        setCandidates(null)
        setCandidatesError(error?.message || "Unable to search candidates.")
      } finally {
        if (active) setCandidatesLoading(false)
      }
    }

    loadCandidates()

    return () => {
      active = false
      controller.abort()
    }
  }, [filters, searchRetryKey, selectedJobId, postings, postingsLoading])

  function retryPostings() {
    setPostingsLoading(true)
    setPostingsError("")
    setPostingsRetryKey((value) => value + 1)
  }

  function changeJob(event) {
    setCandidatesLoading(true)
    setCandidatesError("")
    const nextJob = (postings ?? []).find(
      (job) => String(job.id) === event.target.value,
    )
    if (nextJob?.is_blind) {
      setFilters((current) => ({ ...current, q: "", location: "" }))
    }
    setSelectedJobId(event.target.value)
  }

  function applyFilters(next) {
    setCandidatesLoading(true)
    setCandidatesError("")
    setFilters(next)
  }

  function retrySearch() {
    setCandidatesLoading(true)
    setCandidatesError("")
    setSearchRetryKey((value) => value + 1)
  }

  const selectedJob =
    (postings ?? []).find((job) => String(job.id) === selectedJobId) ?? null
  const hasSelectedPosting = selectedJob !== null
  const masked = Boolean(selectedJob?.is_blind)
  const candidateResultsLoading = hasSelectedPosting && candidatesLoading
  const resultCount = hasSelectedPosting ? candidates?.length ?? 0 : 0

  return (
    <div className="min-h-screen bg-canvas pb-16">
      <main className="mx-auto max-w-7xl px-4 pt-6 sm:px-6 lg:px-8">
        <Link to="/recruiter" className="text-sm font-medium text-brand-700 hover:text-brand-800">
          ← Back to job postings
        </Link>

        <header className="mt-4 max-w-3xl">
          <p className="text-xs font-bold uppercase tracking-[0.2em] text-brand-700">
            Candidate discovery
          </p>
          <h1 className="mt-2 text-3xl font-bold tracking-tight text-ink-950">
            Candidate directory
          </h1>
          <p className="mt-2 text-sm leading-6 text-ink-600">
            Filter candidate profiles by the fields the backend supports. Opening
            a profile requires a job context, because that is what applies the
            posting&apos;s blind-hiring rules.
          </p>
        </header>

        <Card className="mt-6 p-5 sm:p-6">
          <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)] lg:items-end">
            <Field
              label="Review against job"
              hint="Directory results, profile views and blind-hiring masking use this posting."
            >
              <Select
                value={selectedJobId}
                onChange={changeJob}
                disabled={postingsLoading || !postings || postings.length === 0}
              >
                {!postings || postings.length === 0 ? (
                  <option value="">No job postings available</option>
                ) : (
                  postings.map((job) => (
                    <option key={job.id} value={String(job.id)}>
                      {job.title}{job.is_blind ? " (blind review)" : ""}
                    </option>
                  ))
                )}
              </Select>
            </Field>

            {selectedJob ? (
              <div className="rounded-xl border border-ink-200 bg-ink-50/60 p-4">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="font-semibold text-ink-950">{selectedJob.title}</p>
                  <Badge tone={selectedJob.is_active ? "success" : "neutral"}>
                    {selectedJob.is_active ? "Active" : "Closed"}
                  </Badge>
                  {selectedJob.is_blind && <Badge tone="info">Blind review</Badge>}
                </div>
                <p className="mt-1 text-xs text-ink-500">
                  {selectedJob.company || "Company not specified"}
                  {jobLocation(selectedJob) ? ` · ${jobLocation(selectedJob)}` : ""}
                </p>
                <Link
                  to={`/recruiter/jobs/${selectedJob.id}`}
                  className="mt-2 inline-block text-sm font-medium text-brand-700 hover:text-brand-800"
                >
                  Open this job workspace
                </Link>
              </div>
            ) : (
              <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
                {postingsLoading
                  ? "Loading your postings…"
                  : postingsError
                    ? "Retry the job postings above to open profiles in a review context."
                    : "Create a job posting to open candidate profiles in a review context."}
              </div>
            )}
          </div>

          {postingsError && (
            <div role="alert" className="mt-4 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
              <p>{postingsError}</p>
              <Button variant="secondary" size="sm" className="mt-3" onClick={retryPostings}>
                Retry job postings
              </Button>
            </div>
          )}

          {!postingsLoading && !postingsError && postings && postings.length === 0 && (
            <p className="mt-4 text-sm text-ink-600">
              You have no postings yet.{" "}
              <Link to="/recruiter" className="font-medium text-brand-700 underline">
                Create one
              </Link>{" "}
              to give candidate profiles a review context.
            </p>
          )}

          {masked && (
            <p className="mt-4 rounded-xl border border-sky-200 bg-sky-50 p-4 text-sm text-sky-900">
              Only candidates with an approved application for this posting are
              shown. Names and resume content are masked during blind review;
              search by name and location is disabled.
            </p>
          )}

          {!masked && selectedJob && (
            <p className="mt-4 text-xs leading-5 text-ink-500">
              Only candidates with an approved application for this posting are
              shown. Candidate discovery uses the resume version submitted for
              this application and does not expose account contact details.
            </p>
          )}
        </Card>

        <section aria-labelledby="filters-heading" className="mt-8">
          <h2 id="filters-heading" className="text-xl font-bold tracking-tight text-ink-950">
            Search and filter
          </h2>
          <Card className="mt-3 p-5 sm:p-6">
            <CandidateFilters busy={candidatesLoading} blind={masked} onApply={applyFilters} />
          </Card>
        </section>

        <section aria-labelledby="results-heading" className="mt-8">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 id="results-heading" className="text-xl font-bold tracking-tight text-ink-950">
                Candidates
              </h2>
              <p className="mt-1 text-sm text-ink-600" role="status">
                {candidateResultsLoading
                  ? "Searching candidates…"
                  : `${resultCount} ${resultCount === 1 ? "candidate" : "candidates"} found`}
              </p>
            </div>
          </div>

          {candidateResultsLoading && (
            <div className="mt-4 grid gap-5 md:grid-cols-2" aria-busy="true">
              <Skeleton className="h-64 w-full" />
              <Skeleton className="h-64 w-full" />
            </div>
          )}

          {hasSelectedPosting && !candidateResultsLoading && candidatesError && (
            <Card className="mt-4 p-8 text-center">
              <p className="font-semibold text-ink-900">We couldn&apos;t search candidates.</p>
              <p className="mt-2 text-sm text-ink-600">{candidatesError}</p>
              <Button variant="secondary" size="sm" className="mt-4" onClick={retrySearch}>
                Try again
              </Button>
            </Card>
          )}

          {hasSelectedPosting && !candidateResultsLoading && !candidatesError && candidates && candidates.length === 0 && (
            <Card className="mt-4 p-10 text-center">
              <h3 className="text-lg font-semibold text-ink-950">No candidates match these filters</h3>
              <p className="mx-auto mt-2 max-w-xl text-sm leading-6 text-ink-600">
                Clear a filter and try again. The directory lists real candidate
                accounts only.
              </p>
            </Card>
          )}

          {hasSelectedPosting && !candidateResultsLoading && !candidatesError && candidates && candidates.length > 0 && (
            <div className="mt-4 grid items-stretch gap-5 md:grid-cols-2">
              {candidates.map((candidate) => (
                <CandidateDirectoryCard
                  key={candidate.candidate_ref ?? candidate.user_id}
                  candidate={candidate}
                  job={selectedJob}
                  masked={masked}
                />
              ))}
            </div>
          )}
        </section>
      </main>
    </div>
  )
}

export default RecruiterCandidateDirectory
