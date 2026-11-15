import { useCallback, useEffect, useRef, useState } from "react"
import { Link, useLocation, useNavigate } from "react-router-dom"
import { useAuth } from "../context/authContext"
import { cn } from "../utils/cn"

const CANDIDATE_LINKS = [
  { to: "/dashboard", label: "Dashboard" },
  { to: "/upload-resume", label: "Resume" },
  { to: "/resume-ai", label: "Resume AI Lab" },
  { to: "/ats", label: "ATS Analysis" },
  { to: "/copilot", label: "Copilot" },
  { to: "/applications", label: "Applications" },
  { to: "/learning", label: "Learning" },
  { to: "/profile", label: "Profile" },
]

const RECRUITER_LINKS = [
  { to: "/recruiter", label: "Workspace" },
  { to: "/recruiter/candidates", label: "Candidates" },
  { to: "/recruiter/applications", label: "Applications" },
]

// The candidate bar carries ten destinations in total. Nine pills plus the
// account controls do not fit inside the 80rem header at 1024-1440px, so the
// bar shows the five core destinations from `lg`, the three secondary tools
// from `2xl`, and the drawer always carries the complete set.
const CANDIDATE_PRIMARY_PATHS = [
  "/dashboard",
  "/upload-resume",
  "/copilot",
  "/applications",
  "/profile",
]
const CANDIDATE_PRIMARY = CANDIDATE_LINKS.filter((item) =>
  CANDIDATE_PRIMARY_PATHS.includes(item.to)
)
const CANDIDATE_SECONDARY = CANDIDATE_LINKS.filter(
  (item) => !CANDIDATE_PRIMARY_PATHS.includes(item.to)
)

const DRAWER_LINK_CLASS =
  "flex min-h-11 items-center rounded-(--radius-control) px-3 text-sm font-medium transition-colors"

function Navbar() {
  const location = useLocation()
  const navigate = useNavigate()
  const { isAuthenticated, user, logout } = useAuth()
  // The drawer remembers which route it was opened on, so a navigation closes
  // it without an effect that would setState during render.
  const [menuPath, setMenuPath] = useState(null)
  const menuOpen = menuPath === location.pathname
  const closeMenu = useCallback(() => setMenuPath(null), [])
  const panelRef = useRef(null)
  const triggerRef = useRef(null)

  const isCandidate = user?.role === "candidate"
  const roleLinks = isCandidate ? CANDIDATE_LINKS : RECRUITER_LINKS
  const primaryLinks = isCandidate ? CANDIDATE_PRIMARY : RECRUITER_LINKS
  const secondaryLinks = isCandidate ? CANDIDATE_SECONDARY : []

  const isActive = (path) =>
    path === "/"
      ? location.pathname === path
      : location.pathname === path || location.pathname.startsWith(`${path}/`)

  const linkClass = (path) =>
    cn(
      "inline-flex min-h-10 shrink-0 items-center whitespace-nowrap rounded-full px-3.5 py-2 text-sm font-medium transition-colors duration-200",
      "focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600",
      isActive(path)
        ? "bg-brand-50 text-brand-800 shadow-xs"
        : "text-ink-600 hover:bg-ink-100 hover:text-ink-950"
    )

  const drawerLinkClass = (path) =>
    cn(
      DRAWER_LINK_CLASS,
      isActive(path)
        ? "bg-brand-50 text-brand-800"
        : "text-ink-700 hover:bg-ink-100"
    )

  function handleLogout() {
    logout()
    closeMenu()
    navigate("/login", { replace: true })
  }

  // The drawer only exists below `lg`. If the viewport grows past that
  // breakpoint while it is open, the drawer is hidden by CSS but its scroll
  // lock would stay on the body, making the whole page unscrollable. Close it.
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return undefined
    const desktop = window.matchMedia("(min-width: 1024px)")
    const handleChange = (event) => {
      if (event.matches) closeMenu()
    }
    desktop.addEventListener("change", handleChange)
    return () => desktop.removeEventListener("change", handleChange)
  }, [closeMenu])

  useEffect(() => {
    if (!menuOpen) return undefined
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = "hidden"
    panelRef.current?.querySelector("a, button")?.focus()

    const handleKeyDown = (event) => {
      if (event.key === "Escape") {
        closeMenu()
        triggerRef.current?.focus()
      }
    }
    document.addEventListener("keydown", handleKeyDown)
    return () => {
      document.removeEventListener("keydown", handleKeyDown)
      document.body.style.overflow = previousOverflow
    }
  }, [closeMenu, menuOpen])

  const drawerLinks = [
    { to: "/", label: "Home" },
    ...(isAuthenticated ? roleLinks : []),
    ...(isAuthenticated ? [{ to: "/settings", label: "Settings" }] : []),
  ]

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
        <nav
          aria-label="Primary navigation"
          className="mx-auto flex w-full max-w-7xl items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8"
        >
          <Link
            to="/"
            className="group flex shrink-0 items-center gap-3 rounded-xl focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-brand-600"
          >
            <span
              aria-hidden="true"
              className="flex h-10 w-10 items-center justify-center rounded-2xl bg-brand-700 text-sm font-bold tracking-tight text-white shadow-sm transition-transform duration-200 group-hover:-rotate-3 group-hover:scale-105"
            >
              C
            </span>
            <span className="flex flex-col leading-tight">
              <span className="text-[15px] font-semibold tracking-tight text-ink-950">
                CareerMatch <span className="font-normal text-brand-700">AI</span>
              </span>
              <span className="mt-1 hidden text-[10px] font-medium uppercase tracking-[0.18em] text-ink-500 sm:block">
                Career intelligence
              </span>
            </span>
          </Link>

          {/* Desktop navigation */}
          <div className="hidden min-w-0 items-center gap-1 lg:flex">
            <Link
              to="/"
              className={
                isAuthenticated ? cn(linkClass("/"), "hidden 2xl:inline-flex") : linkClass("/")
              }
              aria-current={isActive("/") ? "page" : undefined}
            >
              Home
            </Link>
            {isAuthenticated
              ? primaryLinks.map((item) => (
                  <Link
                    key={item.to}
                    to={item.to}
                    className={linkClass(item.to)}
                    aria-current={isActive(item.to) ? "page" : undefined}
                  >
                    {item.label}
                  </Link>
                ))
              : null}
            {isAuthenticated
              ? secondaryLinks.map((item) => (
                  <Link
                    key={item.to}
                    to={item.to}
                    className={cn(linkClass(item.to), "hidden 2xl:inline-flex")}
                    aria-current={isActive(item.to) ? "page" : undefined}
                  >
                    {item.label}
                  </Link>
                ))
              : null}
          </div>

          <div className="flex shrink-0 items-center gap-2">
            {isAuthenticated ? (
              <Link
                to="/settings"
                className={cn(linkClass("/settings"), "hidden xl:inline-flex")}
                aria-current={isActive("/settings") ? "page" : undefined}
              >
                Settings
              </Link>
            ) : null}
            {isAuthenticated ? (
              <>
                <span
                  className="hidden max-w-40 truncate px-2 text-xs font-medium text-ink-500 2xl:inline"
                  title={user?.email}
                >
                  {user?.name || (isCandidate ? "Candidate" : "Recruiter")}
                </span>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="max-sm:hidden inline-flex min-h-10 items-center whitespace-nowrap rounded-full border border-ink-200 bg-surface px-4 py-2 text-sm font-semibold text-ink-800 shadow-xs transition hover:border-ink-300 hover:bg-ink-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
                >
                  Sign out
                </button>
              </>
            ) : (
              // Guest actions live in one container so their responsive
              // visibility has a single display rule (below sm the drawer
              // carries them instead).
              <div className="hidden items-center gap-2 sm:flex">
                <Link
                  to="/login"
                  className={linkClass("/login")}
                  aria-current={isActive("/login") ? "page" : undefined}
                >
                  Sign in
                </Link>
                <Link
                  to="/register"
                  className="ml-1 inline-flex min-h-10 items-center rounded-full bg-brand-700 px-5 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-800 hover:shadow-md focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
                  aria-current={isActive("/register") ? "page" : undefined}
                >
                  Create account
                  <span aria-hidden="true" className="ml-2">
                    ↗
                  </span>
                </Link>
              </div>
            )}

            <button
              ref={triggerRef}
              type="button"
              onClick={() => setMenuPath(menuOpen ? null : location.pathname)}
              aria-expanded={menuOpen}
              aria-controls="primary-navigation-drawer"
              aria-label={menuOpen ? "Close navigation menu" : "Open navigation menu"}
              className="inline-flex h-11 w-11 items-center justify-center rounded-full border border-ink-200 bg-surface text-ink-800 shadow-xs transition hover:bg-ink-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 lg:hidden"
            >
              <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" className="h-5 w-5">
                {menuOpen ? <path d="m6 6 12 12M18 6 6 18" /> : <path d="M4 7h16M4 12h16M4 17h16" />}
              </svg>
            </button>
          </div>
        </nav>
      </header>

      {/*
        The drawer is a sibling of <header>, not a child: the header's
        backdrop-blur creates a containing block, which would trap a fixed
        overlay inside the 80px tall header.
      */}
      {menuOpen && (
        <div className="lg:hidden">
          <div
            aria-hidden="true"
            onClick={closeMenu}
            className="fixed inset-0 z-40 bg-ink-950/50 backdrop-blur-xs"
          />
          <div
            ref={panelRef}
            id="primary-navigation-drawer"
            role="dialog"
            aria-modal="true"
            aria-label="Navigation menu"
            className="animate-slide-in fixed inset-y-0 right-0 z-50 flex w-[min(21rem,88vw)] flex-col overflow-y-auto border-l border-ink-200 bg-surface shadow-raised"
          >
            <div className="flex items-center justify-between gap-3 border-b border-ink-200 px-4 py-3">
              <span className="text-xs font-semibold uppercase tracking-[0.16em] text-ink-500">
                Menu
              </span>
              <button
                type="button"
                onClick={closeMenu}
                aria-label="Close menu"
                className="inline-flex h-11 w-11 items-center justify-center rounded-full border border-ink-200 text-ink-700 transition hover:bg-ink-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
              >
                <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" className="h-4 w-4">
                  <path d="m6 6 12 12M18 6 6 18" />
                </svg>
              </button>
            </div>

            <ul className="flex-1 space-y-1 p-3">
              {drawerLinks.map((item) => (
                <li key={item.to}>
                  <Link
                    to={item.to}
                    onClick={closeMenu}
                    aria-current={isActive(item.to) ? "page" : undefined}
                    className={drawerLinkClass(item.to)}
                  >
                    {item.label}
                  </Link>
                </li>
              ))}
            </ul>

            <div className="border-t border-ink-200 p-3">
              {isAuthenticated ? (
                <button
                  type="button"
                  onClick={handleLogout}
                  className="flex min-h-11 w-full items-center justify-center rounded-(--radius-control) border border-ink-200 bg-surface px-3 text-sm font-semibold text-ink-800 transition hover:bg-ink-50"
                >
                  Sign out
                </button>
              ) : (
                <div className="flex gap-2">
                  <Link
                    to="/login"
                    onClick={closeMenu}
                    className="flex min-h-11 flex-1 items-center justify-center rounded-(--radius-control) border border-ink-200 text-sm font-semibold text-ink-800"
                  >
                    Sign in
                  </Link>
                  <Link
                    to="/register"
                    onClick={closeMenu}
                    className="flex min-h-11 flex-1 items-center justify-center rounded-(--radius-control) bg-brand-700 text-sm font-semibold text-white"
                  >
                    Create account
                  </Link>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  )
}

export default Navbar
