import Badge from "../ui/Badge"
import Card from "../ui/Card"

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
        <p className="text-sm text-ink-600">
          Account contact details and other saved profile data are not shared
          through candidate discovery.
        </p>
      </Section>
    </div>
  )
}
