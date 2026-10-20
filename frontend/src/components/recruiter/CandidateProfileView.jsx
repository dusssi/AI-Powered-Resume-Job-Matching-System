import Badge from "../ui/Badge"
import Card from "../ui/Card"
import {
  employmentTypeLabel,
  experienceLevelLabel,
  formatDate,
  formatDateRange,
  formatExperienceYears,
  safeExternalUrl,
  workModeLabel,
} from "../../utils/recruiter"

function Section({ title, children }) {
  return (
    <Card className="p-5 sm:p-6">
      <h2 className="text-lg font-semibold tracking-tight text-ink-950">{title}</h2>
      <div className="mt-4">{children}</div>
    </Card>
  )
}

function Empty({ children }) {
  return <p className="text-sm text-ink-500">{children}</p>
}

function ExternalLink({ href, children }) {
  const safeHref = safeExternalUrl(href)
  if (!safeHref) return null

  return (
    <a
      href={safeHref}
      target="_blank"
      rel="noopener noreferrer"
      className="font-medium text-brand-700 underline decoration-brand-300 underline-offset-2 hover:text-brand-800"
    >
      {children}
    </a>
  )
}

function DateRange({ start, end, current }) {
  const range = formatDateRange(start, end, current)
  if (!range) return null
  return <span className="text-xs text-ink-500">{range}</span>
}

/**
 * Job-relevant candidate profile content.
 *
 * In blind mode the component renders only what the masked API returned
 * and deliberately avoids resume filenames (which frequently contain a
 * person's name). It never attempts to reconstruct a hidden identity from
 * other fields.
 */
export default function CandidateProfileView({ detail, blind = false }) {
  const education = detail.education ?? []
  const experience = detail.experience ?? []
  const projects = detail.projects ?? []
  const certifications = detail.certifications ?? []
  const resumes = detail.resumes ?? []
  const skills = detail.skills ?? []
  const experienceMeta = [
    experienceLevelLabel(detail.experience_level),
    formatExperienceYears(detail.total_experience_years),
  ].filter(Boolean)

  return (
    <div className="space-y-6">
      <Section title="Professional summary">
        {detail.professional_summary ? (
          <p className="whitespace-pre-line text-sm leading-7 text-ink-700">
            {detail.professional_summary}
          </p>
        ) : (
          <Empty>No professional summary provided.</Empty>
        )}
        {experienceMeta.length > 0 && (
          <p className="mt-3 text-xs font-medium uppercase tracking-wide text-ink-500">
            {experienceMeta.join(" · ")}
          </p>
        )}
      </Section>

      <Section title="Skills">
        {skills.length > 0 ? (
          <ul aria-label="Candidate skills" className="flex flex-wrap gap-1.5">
            {skills.map((skill) => (
              <li key={skill}><Badge tone="brand">{skill}</Badge></li>
            ))}
          </ul>
        ) : (
          <Empty>No skills recorded on the profile or resumes.</Empty>
        )}
      </Section>

      <Section title="Contact and links">
        {blind ? (
          <p className="rounded-xl border border-sky-200 bg-sky-50 p-4 text-sm text-sky-900">
            Contact details, location and profile links are hidden because this
            posting uses blind hiring. Turning the posting&apos;s blind flag off
            is the explicit action that reveals them.
          </p>
        ) : (
          <dl className="grid gap-3 text-sm sm:grid-cols-2">
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-ink-500">Phone</dt>
              <dd className="mt-1 text-ink-800">{detail.phone || "Not provided"}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-ink-500">Location</dt>
              <dd className="mt-1 text-ink-800">
                {[detail.current_city, detail.current_state, detail.current_country]
                  .filter(Boolean)
                  .join(", ") || "Not provided"}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-ink-500">LinkedIn</dt>
              <dd className="mt-1 text-ink-800">
                {safeExternalUrl(detail.linkedin_url) ? (
                  <ExternalLink href={detail.linkedin_url}>Open LinkedIn profile</ExternalLink>
                ) : "Not provided"}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-ink-500">Portfolio</dt>
              <dd className="mt-1 text-ink-800">
                {safeExternalUrl(detail.portfolio_url) ? (
                  <ExternalLink href={detail.portfolio_url}>Open portfolio</ExternalLink>
                ) : "Not provided"}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-ink-500">GitHub</dt>
              <dd className="mt-1 text-ink-800">
                {safeExternalUrl(detail.github_url) ? (
                  <ExternalLink href={detail.github_url}>Open GitHub profile</ExternalLink>
                ) : "Not provided"}
              </dd>
            </div>
          </dl>
        )}
      </Section>

      <Section title="Experience">
        {experience.length === 0 ? (
          <Empty>No experience entries provided.</Empty>
        ) : (
          <ol className="space-y-5">
            {experience.map((entry) => (
              <li key={entry.id} className="border-b border-ink-100 pb-5 last:border-0 last:pb-0">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <h3 className="font-semibold text-ink-950">
                    {entry.title || "Role"}
                    {entry.company ? <span className="font-normal text-ink-600"> · {entry.company}</span> : null}
                  </h3>
                  <DateRange start={entry.start_date} end={entry.end_date} current={entry.is_current} />
                </div>
                <p className="mt-1 text-xs text-ink-500">
                  {[
                    employmentTypeLabel(entry.employment_type),
                    workModeLabel(entry.work_mode),
                    entry.location,
                  ].filter(Boolean).join(" · ")}
                </p>
                {entry.description && (
                  <p className="mt-2 whitespace-pre-line text-sm leading-6 text-ink-700">
                    {entry.description}
                  </p>
                )}
              </li>
            ))}
          </ol>
        )}
      </Section>

      <Section title="Education">
        {education.length === 0 ? (
          <Empty>No education entries provided.</Empty>
        ) : (
          <ol className="space-y-5">
            {education.map((entry) => (
              <li key={entry.id} className="border-b border-ink-100 pb-5 last:border-0 last:pb-0">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <h3 className="font-semibold text-ink-950">{entry.institution || "Institution"}</h3>
                  <DateRange start={entry.start_date} end={entry.end_date} current={entry.is_ongoing} />
                </div>
                <p className="mt-1 text-sm text-ink-700">
                  {[entry.degree, entry.field_of_study].filter(Boolean).join(" · ") || "Qualification details not provided"}
                </p>
                {entry.grade && <p className="mt-1 text-xs text-ink-500">Grade: {entry.grade}</p>}
                {entry.description && (
                  <p className="mt-2 whitespace-pre-line text-sm leading-6 text-ink-700">
                    {entry.description}
                  </p>
                )}
              </li>
            ))}
          </ol>
        )}
      </Section>

      <Section title="Projects">
        {projects.length === 0 ? (
          <Empty>No project entries provided.</Empty>
        ) : (
          <ol className="space-y-5">
            {projects.map((entry) => (
              <li key={entry.id} className="border-b border-ink-100 pb-5 last:border-0 last:pb-0">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <h3 className="font-semibold text-ink-950">{entry.name || "Project"}</h3>
                  <DateRange start={entry.start_date} end={entry.end_date} />
                </div>
                {entry.role && <p className="mt-1 text-sm text-ink-700">{entry.role}</p>}
                {safeExternalUrl(entry.url) && (
                  <p className="mt-1 text-sm"><ExternalLink href={entry.url}>Open project</ExternalLink></p>
                )}
                {entry.description && (
                  <p className="mt-2 whitespace-pre-line text-sm leading-6 text-ink-700">
                    {entry.description}
                  </p>
                )}
                {entry.skills?.length > 0 && (
                  <ul aria-label="Project skills" className="mt-2 flex flex-wrap gap-1.5">
                    {entry.skills.map((skill) => (
                      <li key={skill}><Badge tone="neutral">{skill}</Badge></li>
                    ))}
                  </ul>
                )}
              </li>
            ))}
          </ol>
        )}
      </Section>

      <Section title="Certifications">
        {certifications.length === 0 ? (
          <Empty>No certifications provided.</Empty>
        ) : (
          <ol className="space-y-5">
            {certifications.map((entry) => (
              <li key={entry.id} className="border-b border-ink-100 pb-5 last:border-0 last:pb-0">
                <h3 className="font-semibold text-ink-950">{entry.name || "Certification"}</h3>
                {entry.issuing_organization && (
                  <p className="mt-1 text-sm text-ink-700">{entry.issuing_organization}</p>
                )}
                <p className="mt-1 text-xs text-ink-500">
                  {[
                    entry.issue_date ? `Issued ${formatDate(entry.issue_date)}` : "",
                    entry.expiry_date ? `Expires ${formatDate(entry.expiry_date)}` : "",
                    entry.credential_id ? `Credential ${entry.credential_id}` : "",
                  ].filter(Boolean).join(" · ")}
                </p>
                {safeExternalUrl(entry.credential_url) && (
                  <p className="mt-1 text-sm"><ExternalLink href={entry.credential_url}>Verify credential</ExternalLink></p>
                )}
              </li>
            ))}
          </ol>
        )}
      </Section>

      <Section title="Resumes">
        {resumes.length === 0 ? (
          <Empty>No resumes uploaded for this candidate.</Empty>
        ) : (
          <ul className="space-y-3">
            {resumes.map((resume) => (
              <li key={resume.resume_id} className="rounded-xl border border-ink-100 bg-ink-50/60 p-4">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <p className="text-sm font-medium text-ink-900">
                    {blind ? "Resume on file" : resume.filename || "Resume"}
                  </p>
                  <p className="text-xs text-ink-500">
                    {resume.uploaded_at ? `Uploaded ${formatDate(resume.uploaded_at)}` : ""}
                  </p>
                </div>
                {blind && (
                  <p className="mt-1 text-xs text-ink-500">
                    The filename and raw resume text are withheld during blind review.
                  </p>
                )}
                {resume.skills?.length > 0 && (
                  <p className="mt-2 text-xs text-ink-600">
                    Detected skills: {resume.skills.join(", ")}
                  </p>
                )}
              </li>
            ))}
          </ul>
        )}
      </Section>
    </div>
  )
}
