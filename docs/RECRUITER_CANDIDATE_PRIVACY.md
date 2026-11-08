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
version. Candidate detail returns that version only; it does not return the
candidate's other resumes, private profile collections, account email, phone,
location, or profile links.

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

## Consent and unresolved product decision

The current data model has no candidate-to-recruiter consent or profile
visibility relationship. Applying is treated only as eligibility for
job-specific review of the exact approved resume the candidate submitted. It
is not treated as consent to access the candidate's account profile or other
resumes. This policy does not infer a broader consent grant.

Product owners must decide whether any additional contact or profile data may
be shared, whether a distinct consent action is required, and how long
application data remains recruiter-visible after a rejection or offer. Until
that decision is approved and represented in the data model, this implementation
does not expose account contact details or saved profile data through candidate
discovery.
