# Recruiter Candidate Access Policy

## Eligibility

Candidate discovery, ranking, detail, and shortlist operations are scoped to a
recruiter-owned posting. A candidate is eligible only when that candidate has
submitted an application for that exact posting, the application references an
approved resume version owned by that candidate and targeted to that posting,
and the application status is not saved-only or withdrawn.

The application relationship permits review of that posting's submitted resume
and does not authorize platform-wide candidate discovery. Saved opportunities
are private candidate records and do not establish recruiter eligibility.

## Data returned for review

Directory and ranking use skills extracted from the submitted approved resume
version. Candidate detail returns that version and does not return the
candidate's other resumes, private profile collections, or account email.
Profile summary, location, phone, and professional links are returned only
when the candidate separately enables profile sharing for that exact in-platform
application. Consent is off by default and is neither implied by applying nor
reused across postings.

For blind postings, the API masks candidate names and withholds submitted resume
content. Name and location searches are rejected because filtering by those
values could reveal a masked identity. Job-relevant extracted skills remain
available. Posting ownership is checked before any candidate data is queried.
Text search is also unavailable in blind review. Location, experience-level,
and preferred-domain filters are disabled because their current data source is
private account-profile data rather than the submitted application.

The same eligibility rule applies to shortlist creation and recruiter
application listings. Recruiter application responses omit account email;
blind application responses omit candidate user IDs and redact submitted
resume content. Candidate IDs remain in the job-scoped directory and shortlist
responses for the existing shortlist workflow, but those responses contain no
name or account contact details during blind review.

## Candidate-controlled profile consent

The candidate can enable or revoke profile sharing from that application's
details in the candidate application tracker. `PUT /applications/{id}/profile-consent`
is owner-scoped to the authenticated candidate and accepts only an explicit
boolean. Granting requires a recruiter posting, an active application, and the
candidate's exact approved resume version for that posting. Saved-only and
external opportunities cannot grant consent. A revoke remains available even
after the workflow closes.

The application stores current consent state. Each actual change is recorded
in `application_profile_consent_events` with the application, candidate,
posting, new state, and timestamp. Repeating the current value is idempotent
and adds no event. Withdrawal, rejection, and offer transitions revoke sharing.
Recruiter detail rechecks the posting owner, exact application, approved resume
and current consent on each request; revocation removes the profile fields from
subsequent responses. Consent never grants access to other resumes, account
email, profile collections, global candidate discovery, or blind-review
identifiers. Blind review overrides profile consent and keeps shared fields
masked.

Profile-based location, experience, and preferred-domain filters remain
disabled, including for a candidate who granted detail sharing. This avoids
turning an optional detail grant into a separate profile-search permission.
