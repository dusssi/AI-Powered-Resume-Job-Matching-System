import { useState } from "react"
import { Link, useLocation, useNavigate } from "react-router-dom"
import { useAuth } from "../context/authContext"

function Navbar() {
  const location = useLocation()
  const navigate = useNavigate()
  const { isAuthenticated, user, logout } = useAuth()
  const [featuresOpen, setFeaturesOpen] = useState(false)
  const isCandidate = user?.role === "candidate"
  const isActive = (path) => path === "/" ? location.pathname === path : location.pathname === path || location.pathname.startsWith(`${path}/`)
  const linkClass = (path) => `inline-flex min-h-10 items-center rounded-full px-3.5 py-2 text-sm font-medium transition-colors duration-200 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 ${isActive(path) ? "bg-brand-50 text-brand-800 shadow-sm" : "text-ink-600 hover:bg-ink-50 hover:text-ink-950"}`

  function handleLogout() {
    logout()
    navigate("/login")
  }

  const featureLinks = [
    { label: "AI Job Match", detail: "Understand why a role fits", to: isAuthenticated && isCandidate ? "/dashboard" : "/#how-it-works" },
    { label: "Resume Analysis", detail: "Extract skills from your resume", to: isAuthenticated && isCandidate ? "/upload-resume" : "/#capabilities" },
    { label: "Skill Gap & Learning", detail: "Find practical next steps", to: isAuthenticated && isCandidate ? "/learning" : "/#capabilities" },
    { label: "Recruiter Workspace", detail: "Review candidates and roles", to: isAuthenticated && user?.role === "recruiter" ? "/recruiter" : "/#for-teams" },
  ]

  return (
    <>
      {isActive("/profile") && (
        <a href="#profile-main" onClick={() => document.getElementById("profile-main")?.focus()} className="sr-only rounded-lg bg-white px-4 py-3 font-semibold text-ink-950 shadow-lg focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50">
          Skip to profile content
        </a>
      )}
      <header className="sticky top-0 z-40 border-b border-ink-200/70 bg-canvas/90 backdrop-blur-xl">
        <nav aria-label="Primary navigation" className="mx-auto flex w-full max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
          <Link to="/" className="group flex shrink-0 items-center gap-2.5 rounded-xl focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-brand-600" onClick={() => setFeaturesOpen(false)}>
            <span aria-hidden="true" className="flex h-10 w-10 items-center justify-center rounded-2xl bg-brand-700 text-sm font-bold tracking-tight text-white shadow-sm transition-transform duration-200 group-hover:-rotate-3 group-hover:scale-105">C</span>
            <span className="flex flex-col leading-tight">
              <span className="text-[15px] font-semibold tracking-tight text-ink-950">CareerMatch <span className="font-normal text-brand-700">AI</span></span>
              <span className="mt-1 text-[10px] font-medium uppercase tracking-[0.18em] text-ink-500">Career intelligence</span>
            </span>
          </Link>

          <div className="flex max-w-full flex-wrap items-center justify-end gap-1">
            <Link to="/" className={linkClass("/")} aria-current={isActive("/") ? "page" : undefined}>Home</Link>
            <div className="relative">
              <button type="button" aria-expanded={featuresOpen} aria-controls="features-menu" onClick={() => setFeaturesOpen((open) => !open)} onKeyDown={(event) => { if (event.key === "Escape") setFeaturesOpen(false) }} className={`inline-flex min-h-10 items-center gap-2 rounded-full px-3.5 py-2 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 ${featuresOpen ? "bg-brand-50 text-brand-800" : "text-ink-600 hover:bg-ink-50 hover:text-ink-950"}`}>
                Features <span aria-hidden="true" className={`text-[10px] transition-transform ${featuresOpen ? "rotate-180" : ""}`}>▼</span>
              </button>
              {featuresOpen && (
                <div id="features-menu" className="absolute right-0 top-full z-50 mt-3 w-[min(19rem,calc(100vw-2rem))] overflow-hidden rounded-2xl border border-ink-200 bg-white p-2 shadow-[0_20px_60px_rgba(25,29,26,0.16)]" role="menu">
                  {featureLinks.map((item) => (
                    <Link key={item.label} role="menuitem" to={item.to} onClick={() => setFeaturesOpen(false)} className="block rounded-xl px-3.5 py-3 transition-colors hover:bg-brand-50 focus-visible:bg-brand-50 focus-visible:outline-none">
                      <span className="block text-sm font-semibold text-ink-950">{item.label}</span>
                      <span className="mt-1 block text-xs leading-5 text-ink-500">{item.detail}</span>
                    </Link>
                  ))}
                </div>
              )}
            </div>

            {isAuthenticated ? (
              <>
                {isCandidate ? (
                  <>
                    <Link to="/upload-resume" className={linkClass("/upload-resume")} aria-current={isActive("/upload-resume") ? "page" : undefined}>Resume</Link>
                    <Link to="/dashboard" className={linkClass("/dashboard")} aria-current={isActive("/dashboard") ? "page" : undefined}>Matches</Link>
                    <Link to="/learning" className={linkClass("/learning")} aria-current={isActive("/learning") ? "page" : undefined}>Learning</Link>
                    <Link to="/profile" className={linkClass("/profile")} aria-current={isActive("/profile") ? "page" : undefined}>Profile</Link>
                  </>
                ) : (
                  <>
                    <Link to="/recruiter" className={linkClass("/recruiter")} aria-current={isActive("/recruiter") ? "page" : undefined}>Workspace</Link>
                    <Link to="/recruiter/candidates" className={linkClass("/recruiter/candidates")} aria-current={isActive("/recruiter/candidates") ? "page" : undefined}>Candidates</Link>
                  </>
                )}
                <span className="hidden max-w-40 truncate px-3 text-xs font-medium text-ink-500 xl:inline" title={user?.email}>{user?.name || (isCandidate ? "Candidate" : "Recruiter")}</span>
                <button type="button" onClick={handleLogout} className="ml-1 inline-flex min-h-10 items-center rounded-full border border-ink-200 bg-white px-4 py-2 text-sm font-semibold text-ink-800 shadow-sm transition hover:border-ink-300 hover:bg-ink-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600">Sign out</button>
              </>
            ) : (
              <>
                <Link to="/login" className={linkClass("/login")} aria-current={isActive("/login") ? "page" : undefined}>Sign in</Link>
                <Link to="/register" className="ml-1 inline-flex min-h-10 items-center rounded-full bg-ink-950 px-5 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-800 hover:shadow-md focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600" aria-current={isActive("/register") ? "page" : undefined}>Join now <span aria-hidden="true" className="ml-2">↗</span></Link>
              </>
            )}
          </div>
        </nav>
      </header>
    </>
  )
}

export default Navbar
