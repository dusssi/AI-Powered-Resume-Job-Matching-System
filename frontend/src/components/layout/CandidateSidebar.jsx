import { NavLink } from "react-router-dom"

const links = [
  { to: "/dashboard", label: "Overview", end: true },
  { to: "/upload-resume", label: "Resume upload" },
  { to: "/resume-lab", label: "Resume AI Lab" },
  { to: "/applications", label: "Applications" },
  { to: "/openings", label: "Open jobs" },
  { to: "/skill-gap", label: "Skill gaps" },
  { to: "/learning", label: "Learning" },
  { to: "/profile", label: "Profile" },
  { to: "/copilot", label: "Career Copilot" },
]

export default function CandidateSidebar() {
  return (
    <nav aria-label="Candidate workspace" className="rounded-2xl border border-ink-200 bg-white p-3 shadow-sm">
      <p className="px-3 pb-2 pt-1 text-xs font-semibold uppercase tracking-[0.16em] text-ink-500">Candidate workspace</p>
      <ul className="space-y-1">
        {links.map((link) => (
          <li key={link.to}>
            <NavLink to={link.to} end={link.end} className={({ isActive }) => `flex min-h-10 items-center rounded-xl px-3 py-2 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 ${isActive ? "bg-brand-50 text-brand-800" : "text-ink-700 hover:bg-ink-50 hover:text-ink-950"}`}>
              {link.label}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  )
}
