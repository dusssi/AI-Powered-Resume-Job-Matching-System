import { Link } from "react-router-dom"
import { useAuth } from "../context/authContext"

function Home() {
  const { isAuthenticated, user } = useAuth()
  const primaryPath = !isAuthenticated ? "/register" : user?.role === "recruiter" ? "/recruiter" : "/upload-resume"
  const secondaryPath = !isAuthenticated ? "/login" : user?.role === "recruiter" ? "/recruiter/candidates" : "/dashboard"

  return (
    <main className="relative isolate min-h-[calc(100vh-65px)] overflow-hidden">
      <div aria-hidden="true" className="pointer-events-none absolute inset-x-0 top-0 -z-10 h-[680px] bg-[radial-gradient(ellipse_at_78%_16%,rgba(64,120,86,0.12),transparent_42%),linear-gradient(to_bottom,#f8f7f2,rgba(248,247,242,0.2))]" />
      <div aria-hidden="true" className="pointer-events-none absolute right-[-8rem] top-24 -z-10 h-80 w-80 rounded-full border border-brand-200/60 sm:right-[-4rem] sm:h-[26rem] sm:w-[26rem]" />
      <div aria-hidden="true" className="pointer-events-none absolute right-[-3rem] top-44 -z-10 h-56 w-56 rounded-full border border-brand-200/50 sm:right-12 sm:h-[18rem] sm:w-[18rem]" />

      <div className="mx-auto w-full max-w-7xl px-5 pb-16 pt-12 sm:px-8 sm:pb-20 sm:pt-20 lg:px-10 lg:pt-24">
        <section id="how-it-works" className="grid items-center gap-14 lg:grid-cols-[1.02fr_0.98fr] lg:gap-12" aria-labelledby="hero-title">
          <div className="relative z-10">
            <p className="mb-6 inline-flex items-center gap-2 rounded-full border border-brand-200/80 bg-white/80 px-3.5 py-2 text-[11px] font-semibold uppercase tracking-[0.16em] text-brand-800 shadow-sm">
              <span className="flex h-5 w-5 items-center justify-center rounded-full bg-brand-700 text-[10px] text-white" aria-hidden="true">✳</span>
              CareerMatch AI <span className="text-ink-400">/</span> Career intelligence
            </p>
            <h1 id="hero-title" className="max-w-2xl text-[2.7rem] font-semibold leading-[1.06] tracking-[-0.055em] text-ink-950 sm:text-6xl lg:text-[4.25rem]">
              A clearer path from your skills to your <span className="font-serif font-normal italic text-brand-700">next role.</span>
            </h1>
            <p className="mt-6 max-w-xl text-base leading-7 text-ink-600 sm:text-lg sm:leading-8">
              Turn your resume into a focused job search. CareerMatch AI extracts technical skills and compares your experience with live listings using semantic similarity and skill compatibility.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link to={primaryPath} className="group inline-flex min-h-12 items-center justify-center rounded-full bg-brand-700 px-6 py-3 text-sm font-semibold text-white shadow-[0_8px_24px_rgba(36,92,69,0.18)] transition duration-200 hover:-translate-y-0.5 hover:bg-brand-800 hover:shadow-[0_12px_30px_rgba(36,92,69,0.24)] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-brand-600">
                {!isAuthenticated ? "Create your account" : user?.role === "recruiter" ? "Open recruiter workspace" : "Upload a resume"}
                <span aria-hidden="true" className="ml-3 transition-transform group-hover:translate-x-1">↗</span>
              </Link>
              <Link to={secondaryPath} className="inline-flex min-h-12 items-center justify-center rounded-full border border-ink-200 bg-white/80 px-6 py-3 text-sm font-semibold text-ink-900 shadow-sm transition hover:border-ink-300 hover:bg-white focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-brand-600">
                {!isAuthenticated ? "Sign in" : user?.role === "recruiter" ? "Discover candidates" : "View job matches"}
              </Link>
            </div>
            <div className="mt-7 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs font-medium text-ink-500">
              <span className="inline-flex items-center gap-2"><span className="h-1.5 w-1.5 rounded-full bg-brand-600" /> Resume-aware recommendations</span>
              <span className="inline-flex items-center gap-2"><span className="h-1.5 w-1.5 rounded-full bg-brand-600" /> Explainable match signals</span>
            </div>
            <p className="mt-4 max-w-lg text-[11px] leading-5 text-ink-500">Job availability depends on live results from the connected search provider. Match scores are relevance signals, not hiring guarantees.</p>
          </div>

          <div className="relative mx-auto w-full max-w-xl lg:ml-auto">
            <div aria-hidden="true" className="absolute -inset-5 -z-10 rounded-[2rem] bg-brand-100/40 blur-2xl" />
            <div className="overflow-hidden rounded-[1.75rem] border border-white bg-white/90 p-3 shadow-[0_28px_80px_rgba(25,29,26,0.12)] ring-1 ring-ink-200/70 sm:p-4">
              <div className="rounded-[1.25rem] bg-ink-950 p-5 text-white sm:p-6">
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-brand-200">Match intelligence</p>
                    <h2 className="mt-2 text-xl font-semibold tracking-tight sm:text-2xl">Your next move, clearer.</h2>
                    <p className="mt-1 text-xs text-white/60">Illustrative product preview</p>
                  </div>
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl border border-white/10 bg-white/10 text-lg text-brand-200" aria-hidden="true">✳</span>
                </div>
                <div className="mt-6 grid grid-cols-2 gap-3">
                  <div className="rounded-2xl border border-white/10 bg-white/[0.06] p-4">
                    <p className="text-[10px] uppercase tracking-[0.12em] text-white/55">Matching signals</p>
                    <p className="mt-2 text-2xl font-semibold">70 <span className="text-sm font-normal text-white/50">/ 30</span></p>
                    <div className="mt-3 flex h-1.5 overflow-hidden rounded-full bg-white/10"><span className="w-[70%] rounded-full bg-brand-300" /><span className="w-[30%] bg-[#c7ad79]" /></div>
                    <p className="mt-2 text-[10px] text-white/55">Semantic + skill fit</p>
                  </div>
                  <div className="rounded-2xl border border-white/10 bg-white/[0.06] p-4">
                    <p className="text-[10px] uppercase tracking-[0.12em] text-white/55">Workflow</p>
                    <p className="mt-2 text-lg font-semibold">Resume → role</p>
                    <p className="mt-2 text-[10px] leading-4 text-white/55">Extract skills, compare context, explore opportunities.</p>
                  </div>
                </div>
              </div>

              <div className="space-y-3 p-2 pt-4 sm:p-3">
                <div className="flex items-center justify-between px-1 pb-1">
                  <div><p className="text-sm font-semibold text-ink-950">What the platform connects</p><p className="mt-1 text-xs text-ink-500">A simple view of the matching process</p></div>
                  <span className="rounded-full border border-brand-200 bg-brand-50 px-3 py-1 text-[10px] font-semibold text-brand-800">AI-assisted</span>
                </div>
                <div className="flex items-center gap-3 rounded-2xl border border-ink-200/80 bg-white p-3.5">
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-800" aria-hidden="true">01</span>
                  <div className="min-w-0 flex-1"><p className="text-sm font-semibold text-ink-950">Resume understanding</p><p className="mt-1 text-xs leading-5 text-ink-500">PDF text extraction and technical skill detection</p></div>
                  <span className="text-ink-400" aria-hidden="true">↗</span>
                </div>
                <div className="flex items-center gap-3 rounded-2xl border border-ink-200/80 bg-white p-3.5">
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#f4efe3] text-[#80683c]" aria-hidden="true">02</span>
                  <div className="min-w-0 flex-1"><p className="text-sm font-semibold text-ink-950">Semantic comparison</p><p className="mt-1 text-xs leading-5 text-ink-500">Compare context alongside explicit skill overlap</p></div>
                  <span className="text-ink-400" aria-hidden="true">↗</span>
                </div>
                <div className="flex items-center gap-3 rounded-2xl border border-ink-200/80 bg-white p-3.5">
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-ink-50 text-ink-700" aria-hidden="true">03</span>
                  <div className="min-w-0 flex-1"><p className="text-sm font-semibold text-ink-950">Career next steps</p><p className="mt-1 text-xs leading-5 text-ink-500">Review match signals and identify skill gaps</p></div>
                  <span className="text-ink-400" aria-hidden="true">↗</span>
                </div>
              </div>
            </div>
            <p className="mt-4 text-center text-[10px] leading-5 text-ink-500">Illustrative preview — live jobs and scores are loaded from the application, not this graphic.</p>
          </div>
        </section>

        <section id="capabilities" className="mt-20 border-t border-ink-200/80 pt-8 sm:mt-24 sm:pt-10" aria-label="Product capabilities">
          <div className="mb-7 flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
            <div><p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-brand-700">Designed around relevance</p><h2 className="mt-2 text-2xl font-semibold tracking-tight text-ink-950 sm:text-3xl">From resume to informed action.</h2></div>
            <p className="max-w-md text-sm leading-6 text-ink-500">A connected workflow for candidates and recruiter teams, built around the signals behind a match.</p>
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            <article className="rounded-2xl border border-ink-200/80 bg-white/75 p-5 transition duration-200 hover:-translate-y-1 hover:bg-white hover:shadow-lg">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-50 text-sm font-semibold text-brand-800" aria-hidden="true">01</span>
              <h3 className="mt-4 text-sm font-semibold text-ink-950">Resume understanding</h3>
              <p className="mt-2 text-sm leading-6 text-ink-600">PDF text extraction with technical skill detection.</p>
            </article>
            <article className="rounded-2xl border border-ink-200/80 bg-white/75 p-5 transition duration-200 hover:-translate-y-1 hover:bg-white hover:shadow-lg">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#f4efe3] text-sm font-semibold text-[#80683c]" aria-hidden="true">02</span>
              <h3 className="mt-4 text-sm font-semibold text-ink-950">Semantic comparison</h3>
              <p className="mt-2 text-sm leading-6 text-ink-600">Sentence-BERT embeddings help compare context, not just keywords.</p>
            </article>
            <article className="rounded-2xl border border-ink-200/80 bg-white/75 p-5 transition duration-200 hover:-translate-y-1 hover:bg-white hover:shadow-lg">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-ink-50 text-sm font-semibold text-ink-700" aria-hidden="true">03</span>
              <h3 className="mt-4 text-sm font-semibold text-ink-950">Candidate and recruiter spaces</h3>
              <p className="mt-2 text-sm leading-6 text-ink-600">Dedicated workflows with role-aware access and blind-review controls.</p>
            </article>
          </div>
        </section>

        <section id="for-teams" className="mt-16 overflow-hidden rounded-[1.75rem] border border-ink-200/80 bg-white p-6 shadow-sm sm:mt-20 sm:p-10" aria-labelledby="teams-title">
          <div className="grid items-center gap-8 lg:grid-cols-[1fr_auto]">
            <div className="max-w-2xl">
              <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-brand-700">For hiring teams</p>
              <h2 id="teams-title" className="mt-3 text-2xl font-semibold tracking-tight text-ink-950 sm:text-3xl">A clearer view of candidate fit.</h2>
              <p className="mt-3 text-sm leading-6 text-ink-600 sm:text-base">Explore candidate profiles and recruiter workflows with role-aware access. Keep decisions grounded in available profile evidence—not unsupported AI claims.</p>
            </div>
            <Link to={isAuthenticated && user?.role === "recruiter" ? "/recruiter" : "/register"} className="inline-flex min-h-12 items-center justify-center rounded-full bg-ink-950 px-6 py-3 text-sm font-semibold text-white transition hover:bg-brand-800 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-brand-600">
              {isAuthenticated && user?.role === "recruiter" ? "Open recruiter workspace" : "Explore CareerMatch AI"} <span aria-hidden="true" className="ml-3">↗</span>
            </Link>
          </div>
        </section>
      </div>
    </main>
  )
}

export default Home
