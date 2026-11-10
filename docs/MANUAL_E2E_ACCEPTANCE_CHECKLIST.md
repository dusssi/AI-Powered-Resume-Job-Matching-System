# CareerMatch AI manual end-to-end acceptance checklist

This checklist is for the final human acceptance pass after implementation and automated CI checks. Use a staging environment or a fresh disposable database. Do not run the checklist against the restored legacy audit copy or a production database.

Record each item as PASS, FAIL, BLOCKED or NOT TESTED and attach the relevant screenshot, request ID or test evidence. Do not treat a successful page load as proof that the complete workflow works.

## Test environment prerequisites

- [ ] Backend and frontend are running from the same implementation commit.
- [ ] PostgreSQL schema has been safely initialized or adopted using the reviewed migration procedure.
- [ ] Database backup and restore have been rehearsed on a disposable database.
- [ ] Tesseract English OCR runtime is installed.
- [ ] SMTP is configured with a test mailbox if password recovery is being accepted.
- [ ] Copilot provider credentials are configured in a non-production environment if live Copilot is being accepted.
- [ ] Job discovery provider credentials are configured if live external job search is being accepted.
- [ ] No production secrets or real candidate resumes are used in screenshots or shared test reports.

## Candidate journey

### Account and profile
- [ ] Register a candidate account with a unique test email.
- [ ] Verify duplicate email registration is rejected safely.
- [ ] Log in and verify the correct candidate role.
- [ ] Update profile, skills, education, experience, projects and certifications.
- [ ] Verify profile data persists after refresh.
- [ ] Verify candidate-only routes reject recruiter accounts.

### Resume lifecycle
- [ ] Upload a valid text-based PDF.
- [ ] Upload a valid DOCX if enabled by the current implementation.
- [ ] Upload a synthetic scanned PDF and verify OCR text extraction.
- [ ] Upload a corrupt, unsupported, oversized and password-protected file; verify clear errors.
- [ ] Confirm extracted facts against source excerpts.
- [ ] Correct, reject and mark uncertain facts.
- [ ] Verify original uploaded resume remains unchanged.
- [ ] Generate a separate tailored resume version and inspect its evidence.
- [ ] Verify version history, download/export and owner-only access.
- [ ] Verify another candidate cannot read or export this resume.

### Discovery, matching and applications
- [ ] Discover jobs using the configured source.
- [ ] Filter and open a job detail page.
- [ ] Inspect semantic score, skill compatibility score and combined score.
- [ ] Verify the 70% semantic + 30% skill compatibility formula is applied consistently.
- [ ] Inspect matched, missing and underrepresented skills.
- [ ] Save an opportunity without submitting an application.
- [ ] Apply only after an explicit candidate action.
- [ ] Verify the application uses the selected approved resume version.
- [ ] Verify duplicate application behavior and application history.
- [ ] Verify candidate activity feed reflects persisted status history.
- [ ] Verify saved-only opportunities do not appear as recruiter applications.

### Copilot and account security
- [ ] Ask Copilot to summarize the candidate's own resume.
- [ ] Inspect the context-source summary and verify it does not expose full resume text.
- [ ] Verify Copilot cannot access another candidate's resume or applications.
- [ ] Verify provider-unconfigured behavior returns a truthful configuration error.
- [ ] Log out and verify the previous access token is rejected.
- [ ] Request a password reset and verify a generic response.
- [ ] Use the email link before expiry and set a new password.
- [ ] Verify the reset link is single-use and old access tokens are revoked.
- [ ] Verify expired or invalid reset links are rejected.

## Recruiter journey

### Account and job management
- [ ] Register and log in as a recruiter.
- [ ] Verify candidate role cannot access recruiter routes.
- [ ] Create a job posting with required and preferred skills.
- [ ] Edit, activate, close and reopen the posting where supported.
- [ ] Verify another recruiter cannot edit or close this posting.
- [ ] Verify preferred skills are normalized and stored consistently.

### Applicant review and pipeline
- [ ] Apply to the posting from the candidate test account.
- [ ] Verify the application appears only to the owning recruiter.
- [ ] Review candidate information and source evidence.
- [ ] Enable/verify blind review and confirm identifying details remain masked.
- [ ] Verify recruiter consent defaults to OFF and is per application.
- [ ] Shortlist an eligible applicant.
- [ ] Change application status through the supported workflow.
- [ ] Verify status history and analytics update from persisted records.
- [ ] Verify recruiter activity feed uses pseudonymous candidate references and exposes no candidate email, name, account ID or resume text.
- [ ] Verify another recruiter cannot see this posting's applications or activity.

## Cross-account and authorization checks

- [ ] Candidate A cannot read Candidate B's profile, resumes, facts, matches, saved opportunities or applications.
- [ ] Recruiter A cannot read Recruiter B's postings, applicant lists, shortlist or activity.
- [ ] Candidate role receives 403 for recruiter-only actions.
- [ ] Recruiter role receives 403 for candidate-only actions.
- [ ] Missing, expired and revoked JWTs are rejected.
- [ ] Upload paths and download/export endpoints enforce owner checks.
- [ ] No API response leaks password hashes, reset token hashes, SMTP credentials, provider keys or raw private resume text.
- [ ] Blind-review and consent behavior is verified for both consent states.

## Responsive and accessibility checks

Repeat critical journeys at viewport widths 390, 768, 1024 and 1440 pixels.

- [ ] No horizontal overflow or clipped dialogs.
- [ ] Workspace sidebars and mobile navigation are usable.
- [ ] Keyboard navigation reaches every interactive control.
- [ ] Focus indicators are visible.
- [ ] Inputs have associated labels and useful validation messages.
- [ ] Dialogs can be opened and dismissed accessibly.
- [ ] Loading, empty, error, retry, success and disabled states are understandable.
- [ ] Color is not the only indicator of status.

## Operational acceptance

- [ ] Backend Docker image builds.
- [ ] Frontend Docker image builds.
- [ ] Containers run as non-root where configured.
- [ ] Backend health check succeeds.
- [ ] Frontend SPA routes survive direct navigation and refresh.
- [ ] CORS is restricted to approved origins.
- [ ] TLS is enabled at the deployment edge.
- [ ] Secrets are injected at runtime and are not baked into images.
- [ ] Shared gateway/WAF or Redis-backed rate limiting is configured for multi-worker production.
- [ ] PostgreSQL backup, restore and rollback are rehearsed.
- [ ] Resume uploads use persistent protected storage and backup/retention handling is documented.
- [ ] Logs contain no credentials, reset tokens or full resume content.

## Acceptance record

| Area | Result | Evidence / issue reference | Notes |
|---|---|---|---|
| Candidate journey | NOT TESTED | | |
| Recruiter journey | NOT TESTED | | |
| Cross-account security | NOT TESTED | | |
| Resume OCR and evidence review | NOT TESTED | | |
| Responsive and accessibility | NOT TESTED | | |
| Container and deployment | NOT TESTED | | |
| Backup and recovery | NOT TESTED | | |

## Approval boundaries

The following require explicit owner decisions and must not be silently implemented:

- Account and resume retention duration.
- Treatment of submitted applications after candidate account deletion.
- Transfer, deactivation or retention of recruiter-owned postings after recruiter deletion.
- Consent history and user-role audit retention.
- Physical resume file and backup cleanup.
- Production database adoption, migration execution and deployment.

Passing this checklist is a human acceptance record. It does not replace independent security review or production operational approval.

## Run CI on the implementation branch

The CI workflow supports manual dispatch so a draft/stacked branch can be validated without merging it:

1. Open the repository's Actions tab.
2. Select the CI workflow.
3. Choose Run workflow.
4. Select branch implementation/complete-remaining-work-2026-11-10.
5. Start the workflow and wait for Backend tests, Frontend lint/tests/build, Dependency security audit and PostgreSQL migration integration to finish.
6. Share the run URL or failure logs before treating the implementation as verified.

Do not merge the draft PR merely to trigger validation.
