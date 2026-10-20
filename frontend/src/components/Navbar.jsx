import { Link, useLocation, useNavigate } from "react-router-dom"

import { useAuth } from "../context/authContext"

function Navbar() {
  const location = useLocation()
  const navigate = useNavigate()
  const { isAuthenticated, user, logout } = useAuth()
  const isCandidate = user?.role === "candidate"
  const isActive = (path) => location.pathname === path
  const linkClasses = (path) => `rounded-lg px-3 py-2 text-sm font-medium transition focus-visible:ring-2 focus-visible:ring-teal-600 ${
    isActive(path) ? "bg-slate-100 text-slate-950" : "text-slate-600 hover:bg-slate-50 hover:text-slate-950"
  }`

  function handleLogout() {
    logout()
    navigate("/login")
  }

  return (
    <>
      {isActive("/profile") && (
        <a href="#profile-main" className="sr-only rounded-lg bg-white px-4 py-2 text-slate-900 focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:z-50">
          Skip to profile content
        </a>
      )}
      <nav aria-label="Primary navigation" className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-4 sm:px-6 md:flex-row md:items-center md:justify-between lg:px-8">
          <Link to="/" className="shrink-0 text-lg font-bold tracking-tight text-slate-950">ResumeMatch AI</Link>
          <div className="flex flex-wrap items-center gap-1">
            <Link to="/" className={linkClasses("/")} aria-current={isActive("/") ? "page" : undefined}>Home</Link>
            {isAuthenticated ? (
              <>
                {isCandidate ? (
                  <>
                    <Link to="/upload-resume" className={linkClasses("/upload-resume")} aria-current={isActive("/upload-resume") ? "page" : undefined}>Upload Resume</Link>
                    <Link to="/dashboard" className={linkClasses("/dashboard")} aria-current={isActive("/dashboard") ? "page" : undefined}>Dashboard</Link>
                    <Link to="/learning" className={linkClasses("/learning")} aria-current={isActive("/learning") ? "page" : undefined}>My Learning</Link>
                    <Link to="/profile" className={linkClasses("/profile")} aria-current={isActive("/profile") ? "page" : undefined}>My Profile</Link>
                  </>
                ) : (
                  <>
                    <Link to="/recruiter" className={linkClasses("/recruiter")} aria-current={isActive("/recruiter") ? "page" : undefined}>Recruiter Dashboard</Link>
                    <Link to="/recruiter/candidates" className={linkClasses("/recruiter/candidates")} aria-current={isActive("/recruiter/candidates") ? "page" : undefined}>Candidates</Link>
                  </>
                )}
                <button type="button" onClick={handleLogout} className="ml-1 rounded-lg bg-slate-950 px-3 py-2 text-sm font-semibold text-white hover:bg-slate-800">Logout</button>
              </>
            ) : (
              <>
                <Link to="/login" className={linkClasses("/login")} aria-current={isActive("/login") ? "page" : undefined}>Login</Link>
                <Link to="/register" className="ml-1 rounded-lg bg-slate-950 px-3 py-2 text-sm font-semibold text-white hover:bg-slate-800">Register</Link>
              </>
            )}
          </div>
        </div>
      </nav>
    </>
  )
}

export default Navbar
