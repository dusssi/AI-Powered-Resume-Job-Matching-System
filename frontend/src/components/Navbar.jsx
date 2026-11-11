import { useRef, useState } from "react"
import { Link, useLocation, useNavigate } from "react-router-dom"
import { useAuth } from "../context/authContext"

function Navbar() {
  const location = useLocation()
  const navigate = useNavigate()
  const [menuOpenForPath, setMenuOpenForPath] = useState(null)
  const menuToggleRef = useRef(null)
  const menuOpen = menuOpenForPath === location.pathname
  const { isAuthenticated, user, logout } = useAuth()

  function handleNavigationKeyDown(event) {
    if (event.key === "Escape" && menuOpen) {
      setMenuOpenForPath(null)
      menuToggleRef.current?.focus()
    }
  }
  const isCandidate = user?.role === "candidate"
  const isActive = (path) => path === "/"
    ? location.pathname === path
    : path === "/recruiter"
      ? location.pathname === path || location.pathname.startsWith("/recruiter/jobs/")
      : location.pathname === path || location.pathname.startsWith(`${path}/`)
  const linkClass = (path) => `inline-flex min-h-10 items-center rounded-full px-4 py-2 text-sm font-medium transition-colors duration-200 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 ${isActive(path) ? "bg-brand-50 text-brand-800 shadow-sm" : "text-ink-600 hover:bg-ink-50 hover:text-ink-950"}`

  async function handleLogout() {
    setMenuOpenForPath(null)
    await logout()
    navigate("/login", { replace: true })
  }

  function closeMenu() {
    setMenuOpenForPath(null)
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
      <header className="sticky top-0 z-40 border-b border-ink-200/80 bg-canvas/90 backdrop-blur-xl">
        <nav aria-label="Primary navigation" onKeyDown={handleNavigationKeyDown} className="mx-auto flex w-full max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
          <Link to="/" onClick={closeMenu} className="group flex shrink-0 items-center gap-3 rounded-xl focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-brand-600">
            <span aria-hidden="true" className="flex h-10 w-10 items-center justify-center rounded-2xl bg-brand-700 text-sm font-bold tracking-tight text-white shadow-sm transition-transform duration-200 group-hover:-rotate-3 group-hover:scale-105">C</span>
            <span className="flex flex-col leading-tight">
              <span className="text-[15px] font-semibold tracking-tight text-ink-950">CareerMatch <span className="font-normal text-brand-700">AI</span></span>
              <span className="mt-1 text-[10px] font-medium uppercase tracking-[0.18em] text-ink-500">Career intelligence</span>
            </span>
          </Link>

          <button
            ref={menuToggleRef}
            type="button"
            className="inline-flex min-h-10 items-center justify-center gap-2 rounded-full border border-ink-200 bg-white px-4 py-2 text-sm font-semibold text-ink-800 shadow-sm transition hover:bg-ink-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 sm:hidden"
            aria-controls="primary-navigation-links"
            aria-expanded={menuOpen}
            aria-label={menuOpen ? "Close navigation menu" : "Open navigation menu"}
            onClick={() => setMenuOpenForPath(menuOpen ? null : location.pathname)}
          >
            <span aria-hidden="true">{menuOpen ? "✕" : "☰"}</span>
            <span>{menuOpen ? "Close" : "Menu"}</span>
          </button>

          <div
            id="primary-navigation-links"
            className={`${menuOpen ? "flex" : "hidden"} w-full flex-col items-stretch gap-1 border-t border-ink-200 pt-3 sm:flex sm:w-auto sm:flex-row sm:flex-wrap sm:items-center sm:justify-end sm:border-0 sm:pt-0`}
          >
            <Link to="/" onClick={closeMenu} className={linkClass("/")} aria-current={isActive("/") ? "page" : undefined}>Home</Link>
            {isAuthenticated ? (
              <>
                {isCandidate ? (
                  <>
                    <Link to="/upload-resume" onClick={closeMenu} className={linkClass("/upload-resume")} aria-current={isActive("/upload-resume") ? "page" : undefined}>Resume</Link>
                    <Link to="/dashboard" onClick={closeMenu} className={linkClass("/dashboard")} aria-current={isActive("/dashboard") ? "page" : undefined}>Matches</Link>
                    <Link to="/applications" onClick={closeMenu} className={linkClass("/applications")} aria-current={isActive("/applications") ? "page" : undefined}>Applications</Link>
                    <Link to="/openings" onClick={closeMenu} className={linkClass("/openings")} aria-current={isActive("/openings") ? "page" : undefined}>Open jobs</Link>
                    <Link to="/learning" onClick={closeMenu} className={linkClass("/learning")} aria-current={isActive("/learning") ? "page" : undefined}>Learning</Link>
                    <Link to="/profile" onClick={closeMenu} className={linkClass("/profile")} aria-current={isActive("/profile") ? "page" : undefined}>Profile</Link>
                    <Link to="/copilot" onClick={closeMenu} className={linkClass("/copilot")} aria-current={isActive("/copilot") ? "page" : undefined}>Copilot</Link>
                  </>
                ) : (
                  <>
                    <Link to="/recruiter" onClick={closeMenu} className={linkClass("/recruiter")} aria-current={isActive("/recruiter") ? "page" : undefined}>Workspace</Link>
                    <Link to="/recruiter/analytics" onClick={closeMenu} className={linkClass("/recruiter/analytics")} aria-current={isActive("/recruiter/analytics") ? "page" : undefined}>Analytics</Link>
                    <Link to="/recruiter/candidates" onClick={closeMenu} className={linkClass("/recruiter/candidates")} aria-current={isActive("/recruiter/candidates") ? "page" : undefined}>Candidates</Link>
                    <Link to="/recruiter/integrations" onClick={closeMenu} className={linkClass("/recruiter/integrations")} aria-current={isActive("/recruiter/integrations") ? "page" : undefined}>Integrations</Link>
                  </>
                )}
                <span className="hidden max-w-40 truncate px-3 text-xs font-medium text-ink-500 xl:inline" title={user?.email}>{user?.name || (isCandidate ? "Candidate" : "Recruiter")}</span>
                <button type="button" onClick={handleLogout} className="ml-1 inline-flex min-h-10 items-center justify-center rounded-full border border-ink-200 bg-white px-4 py-2 text-sm font-semibold text-ink-800 shadow-sm transition hover:border-ink-300 hover:bg-ink-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600">Sign out</button>
              </>
            ) : (
              <>
                <Link to="/login" onClick={closeMenu} className={linkClass("/login")} aria-current={isActive("/login") ? "page" : undefined}>Sign in</Link>
                <Link to="/register" onClick={closeMenu} className="ml-1 inline-flex min-h-10 items-center justify-center rounded-full bg-brand-700 px-5 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-800 hover:shadow-md focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600" aria-current={isActive("/register") ? "page" : undefined}>Create account <span aria-hidden="true" className="ml-2">↗</span></Link>
              </>
            )}
          </div>
        </nav>
      </header>
    </>
  )
}

export default Navbar
