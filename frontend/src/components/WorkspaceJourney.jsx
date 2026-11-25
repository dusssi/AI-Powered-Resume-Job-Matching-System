import { NavLink, useLocation } from "react-router-dom"
import { useAuth } from "../context/authContext"

const candidate = [["/profile", "Profile"], ["/upload-resume", "Resume"], ["/dashboard", "Matches"], ["/ats", "ATS review"], ["/learning", "Learning"], ["/resume-ai", "AI Lab"], ["/applications", "Applications"], ["/copilot", "Copilot"]]
const recruiter = [["/recruiter", "Overview"], ["/recruiter/candidates", "Talent directory"], ["/recruiter/applications", "Applications"]]

export default function WorkspaceJourney() {
  const { user, isAuthenticated } = useAuth()
  const { pathname } = useLocation()
  if (!isAuthenticated || ["/", "/login", "/register"].includes(pathname)) return null
  const steps = user?.role === "recruiter" ? recruiter : candidate
  return <div className="border-b border-brand-100 bg-gradient-to-r from-brand-50 via-white to-ink-50 px-4 py-3 sm:px-6 lg:px-8">
    <nav aria-label="Workspace journey" className="mx-auto flex max-w-7xl gap-2 overflow-x-auto py-1">
      {steps.map(([to, title], index) => <NavLink end key={to} to={to} className={({ isActive }) => `flex min-h-11 shrink-0 items-center gap-2 rounded-xl border px-3 text-sm font-medium transition-colors ${isActive ? "border-brand-700 bg-brand-700 text-white shadow-sm" : "border-transparent text-ink-700 hover:border-brand-200 hover:bg-white"}`}><span aria-hidden="true" className="text-xs opacity-80">{String(index + 1).padStart(2, "0")}</span>{title}</NavLink>)}
    </nav>
  </div>
}
