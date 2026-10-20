import { Link } from "react-router-dom"
import { useAuth } from "../context/authContext"

function Home() {
  const { isAuthenticated, user } = useAuth()
  const primaryPath = !isAuthenticated ? "/register" : user?.role === "recruiter" ? "/recruiter" : "/upload-resume"
  const secondaryPath = !isAuthenticated ? "/login" : user?.role === "recruiter" ? "/recruiter/candidates" : "/dashboard"

  return (
    <main className="mx-auto w-full max-w-6xl px-5 py-12 sm:px-8 sm:py-20">
      <section className="grid items-center gap-12 lg:grid-cols-[1.1fr_0.9fr] lg:gap-16">
        <div>
          <p className="mb-5 inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.16em] text-brand-700">
            <span className="h-2 w-2 rounded-full bg-brand-600" aria-hidden="true" />
            CareerMatch AI · Career intelligence
          </p>
          <h1 className="max-w-2xl text-4xl font-semibold leading-[1.1] tracking-tight text-ink-950 sm:text-5xl lg:text-[3.5rem]">
            A clearer path from your skills to your next role.
          </h1>
          <p className="mt-6 max-w-xl text-base leading-7 text-ink-600 sm:text-lg">
            Turn your resume into a focused job search. CareerMatch AI extracts technical skills and compares your experience with live listings using semantic similarity and skill compatibility.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link to={primaryPath} className="inline-flex min-h-11 items-center justify-center rounded-lg bg-brand-600 px-5 py-3 text-sm font-semibold text-white transition hover:bg-brand-700">
              {!isAuthenticated ? "Create your account" : user?.role === "recruiter" ? "Open recruiter workspace" : "Upload a resume"}
            </Link>
            <Link to={secondaryPath} className="inline-flex min-h-11 items-center justify-center rounded-lg border border-ink-200 bg-white px-5 py-3 text-sm font-semibold text-ink-900 transition hover:bg-ink-50">
              {!isAuthenticated ? "Sign in" : user?.role === "recruiter" ? "Discover candidates" : "View job matches"}
            </Link>
          </div>
          <p className="mt-4 text-xs leading-5 text-ink-500">Job availability depends on live results from the connected search provider.</p>
        </div>

        <div className="rounded-2xl border border-ink-200 bg-white p-6 shadow-sm sm:p-8">
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-ink-500">How it works</p>
          <ol className="mt-6 divide-y divide-ink-200">
            <li className="flex gap-4 py-5 first:pt-0">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-50 text-sm font-semibold text-brand-700">01</span>
              <div><h2 className="font-semibold text-ink-950">Start with your resume</h2><p className="mt-1 text-sm leading-6 text-ink-600">Upload a PDF and review the technical skills identified from its text.</p></div>
            </li>
            <li className="flex gap-4 py-5">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-50 text-sm font-semibold text-brand-700">02</span>
              <div><h2 className="font-semibold text-ink-950">Explore relevant live roles</h2><p className="mt-1 text-sm leading-6 text-ink-600">Search results are retrieved from Adzuna and compared with your resume.</p></div>
            </li>
            <li className="flex gap-4 pt-5 last:pb-0">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-50 text-sm font-semibold text-brand-700">03</span>
              <div><h2 className="font-semibold text-ink-950">Understand the match</h2><p className="mt-1 text-sm leading-6 text-ink-600">Review the 70% semantic and 30% skill-compatibility components.</p></div>
            </li>
          </ol>
        </div>
      </section>

      <section className="mt-16 border-t border-ink-200 pt-8 sm:mt-20 sm:pt-10" aria-label="Product capabilities">
        <div className="grid gap-6 sm:grid-cols-3 sm:gap-8">
          <div><p className="text-sm font-semibold text-ink-950">Resume understanding</p><p className="mt-2 text-sm leading-6 text-ink-600">PDF text extraction with technical skill detection.</p></div>
          <div><p className="text-sm font-semibold text-ink-950">Semantic comparison</p><p className="mt-2 text-sm leading-6 text-ink-600">Sentence-BERT embeddings help compare context, not just keywords.</p></div>
          <div><p className="text-sm font-semibold text-ink-950">Candidate and recruiter spaces</p><p className="mt-2 text-sm leading-6 text-ink-600">Dedicated workflows with role-aware access and blind-review controls.</p></div>
        </div>
      </section>
    </main>
  )
}

export default Home
