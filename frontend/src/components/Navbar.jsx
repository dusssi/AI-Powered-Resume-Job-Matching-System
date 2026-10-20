import { Link, useLocation, useNavigate } from "react-router-dom"
import { useAuth } from "../context/authContext"

function Navbar() {
  const location = useLocation()
  const navigate = useNavigate()
  const { isAuthenticated, user, logout } = useAuth()
  const isCandidate = user?.role === "candidate"
  const isActive = (path) => path === "/" ? location.pathname === path : location.pathname === path || location.pathname.startsWith(`${path}/`)
  const linkClass = (path) => `rounded-md px-3 py-2 text-sm font-medium transition ${isActive(path) ? "bg-brand-50 text-brand-800" : "text-ink-600 hover:bg-ink-50 hover:text-ink-950"}`

  function handleLogout() {
    logout()
    navigate("/login")
  }

  return (
    <>
      {isActive("/profile") && (
        <a
          href="#profile-main"
          onClick={() => document.getElementById("profile-main")?.focus()}
          className="sr-only rounded-lg bg-white px-4 py-3 font-semibold text-ink-950 shadow-lg focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50"
        >
          Skip to profile content
        </a>
      )}
      <header className="sticky top-0 z-40 border-b border-ink-200 bg-white/95 backdrop-blur-sm">
      <nav aria-label="Primary navigation" className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
        <Link to="/" className="flex shrink-0 items-center gap-2 text-base font-semibold tracking-tight text-ink-950">
          <span aria-hidden="true" className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600 text-xs font-bold text-white">C</span>
          CareerMatch <span className="font-normal text-ink-500">AI</span>
        </Link>

        <div className="flex max-w-full flex-wrap items-center gap-1">
          <Link to="/" className={linkClass("/")} aria-current={isActive("/") ? "page" : undefined}>Home</Link>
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
              <span className="hidden px-2 text-xs text-ink-500 sm:inline" title={user?.email}>{user?.name || (isCandidate ? "Candidate" : "Recruiter")}</span>
              <button type="button" onClick={handleLogout} className="ml-1 min-h-10 rounded-lg border border-ink-200 px-3 py-2 text-sm font-semibold text-ink-800 transition hover:bg-ink-50">Sign out</button>
            </>
          ) : (
            <>
              <Link to="/login" className={linkClass("/login")} aria-current={isActive("/login") ? "page" : undefined}>Sign in</Link>
              <Link to="/register" className="ml-1 inline-flex min-h-10 items-center rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-brand-700" aria-current={isActive("/register") ? "page" : undefined}>Create account</Link>
            </>
          )}
        </div>
      </nav>
      </header>
    </>
  )
}

export default Navbar
