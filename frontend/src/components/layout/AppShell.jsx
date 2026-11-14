import { useLocation } from "react-router-dom"
import { useAuth } from "../../context/authContext"
import CandidateSidebar from "./CandidateSidebar"
import RecruiterSidebar from "./RecruiterSidebar"

const candidateRoutes = ["/upload-resume", "/dashboard", "/profile", "/copilot", "/learning", "/jobs", "/resume-lab", "/resume-ai", "/applications", "/openings", "/skill-gap", "/resume-evidence"]
const recruiterRoutes = ["/recruiter"]

function matchesRoute(pathname, prefixes) {
  return prefixes.some((prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`))
}

export default function AppShell({ children }) {
  const { pathname } = useLocation()
  const { user } = useAuth()
  const candidateArea = user?.role === "candidate" && matchesRoute(pathname, candidateRoutes)
  const recruiterArea = user?.role === "recruiter" && matchesRoute(pathname, recruiterRoutes)
  if (!candidateArea && !recruiterArea) return children
  const Sidebar = candidateArea ? CandidateSidebar : RecruiterSidebar

  return (
    <div className="mx-auto w-full max-w-[90rem] px-4 pb-8 sm:px-6 lg:px-8">
      <div className="mb-4 md:hidden">
        <details className="rounded-2xl border border-ink-200 bg-white p-3 shadow-sm">
          <summary className="cursor-pointer px-2 py-1 text-sm font-semibold text-ink-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600">Workspace navigation</summary>
          <div className="pt-3"><Sidebar /></div>
        </details>
      </div>
      <div className="flex min-w-0 items-start gap-5">
        <aside className="sticky top-24 hidden w-56 shrink-0 md:block"><Sidebar /></aside>
        <div className="min-w-0 flex-1">{children}</div>
      </div>
    </div>
  )
}
