import Badge from "../ui/Badge"
import Card from "../ui/Card"

function safeExternalUrl(value) {
  if (typeof value !== "string") return null
  try {
    const parsed = new URL(value)
    return parsed.protocol === "http:" || parsed.protocol === "https:" ? parsed.href : null
  } catch {
    return null
  }
}

function Section({ title, children }) {
  return (
    <Card className="p-5 sm:p-6">
      <h2 className="text-lg font-semibold tracking-tight text-ink-950">{title}</h2>
      <div className="mt-4">{children}</div>
    </Card>
  )
}

export default function CandidateProfileView({ detail, blind = false }) {
  const skills = detail.skills ?? []
  const submittedResume = detail.submitted_resume
  const resumeContent = blind ? null : submittedResume?.content
  const resumeSections = Array.isArray(resumeContent?.sections)
    ? resumeContent.sections
    : []

  return (
    <div className="space-y-6">
      <Section title="Skills in submitted resume">
        {skills.length > 0 ? (
          <ul aria-label="Candidate skills" className="flex flex-wrap gap-1.5">
            {skills.map((skill) => (
              <li key={skill}><Badge tone="brand">{skill}</Badge></li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-ink-500">No skills detected in the submitted resume.</p>
        )}
      </Section>

      <Section title="Submitted resume">
        {blind || resumeContent?.redacted ? (
          <p className="rounded-xl border border-sky-200 bg-sky-50 p-4 text-sm text-sky-900">
            Resume content is withheld during blind review. Job-relevant skills
            remain available for evaluation.
          </p>
        ) : resumeSections.length > 0 ? (
          <div className="space-y-5">
            <p className="text-xs text-ink-500">
              {submittedResume.variant_name} · Version {submittedResume.version_number}
            </p>
            {resumeSections.map((section, index) => (
              <section key={`${section.heading}-${index}`}>
                <h3 className="font-semibold text-ink-950">{section.heading}</h3>
                <div className="mt-2 space-y-2">
                  {(section.items ?? []).map((item, itemIndex) => (
                    <p
                      key={`${item.text}-${itemIndex}`}
                      className="whitespace-pre-line text-sm leading-6 text-ink-700"
                    >
                      {item.text}
                    </p>
                  ))}
                </div>
              </section>
            ))}
          </div>
        ) : (
          <p className="text-sm text-ink-500">No submitted resume content is available.</p>
        )}
      </Section>

      <Section title="Contact details">
        {detail.profile_sharing_enabled && !blind ? (
          <div className="space-y-2 text-sm text-ink-700">
            <p className="font-medium text-emerald-800">Shared by the candidate for this job.</p>
            {detail.phone && <p>Phone: {detail.phone}</p>}
            {["linkedin_url", "portfolio_url", "github_url"].map((key) => safeExternalUrl(detail[key]) && (
              <p key={key}>
                {key === "linkedin_url" ? "LinkedIn" : key === "portfolio_url" ? "Portfolio" : "GitHub"}: {" "}
                <a className="text-brand-700 underline" href={safeExternalUrl(detail[key])} target="_blank" rel="noreferrer">{detail[key]}</a>
              </p>
            ))}
            {![detail.phone, safeExternalUrl(detail.linkedin_url), safeExternalUrl(detail.portfolio_url), safeExternalUrl(detail.github_url)].some(Boolean) && <p>No contact details were added to the shared profile.</p>}
          </div>
        ) : (
          <p className="text-sm text-ink-600">
            Profile contact details are available only when the candidate grants
            consent for this job. The submitted resume remains scoped to the application.
          </p>
        )}
      </Section>

      {detail.profile_sharing_enabled && !blind && (detail.headline || detail.professional_summary || detail.current_city || detail.current_state || detail.current_country) && <Section title="Shared profile summary">
        {detail.headline && <p className="font-medium text-ink-800">{detail.headline}</p>}
        {detail.professional_summary && <p className="mt-2 whitespace-pre-line text-sm leading-6 text-ink-700">{detail.professional_summary}</p>}
        {[detail.current_city, detail.current_state, detail.current_country].filter(Boolean).length > 0 && <p className="mt-2 text-sm text-ink-600">Location: {[detail.current_city, detail.current_state, detail.current_country].filter(Boolean).join(", ")}</p>}
      </Section>}
    </div>
  )
}
