# Recommendation engine

Phase 2 implementation, 2026-11-23. The legacy skill recommendation endpoint remains compatible.

## Implemented

- `POST /learning/catalog`: deterministic personalized ranking using owned profile skills, optional owned resume, pasted description or owned matched-job snapshot, explicit learning interests and target role.
- Independent filters: course/exam access, certificate cost, credential type, provider, skill, editorial difficulty and maximum known duration. Unknown durations do not pass a duration cap.
- Official catalog includes Coursera, Udemy, edX, Harvard CS50, freeCodeCamp, Microsoft Learn, AWS Skill Builder, Google Cloud Skills Boost, Kaggle and NPTEL/SWAYAM. Collections and exam entries are explicitly distinct from courses.
- `POST /learning/items` accepts a server-validated catalog key. Metadata cannot be supplied by a client. Different resources for the same skill coexist. Re-saving preserves explicit progress.
- `POST /learning/paths/{key}/save` saves a curated sequence transactionally, preserving prior progress. Existing owner-scoped list/update/delete APIs provide persistence.
- Learning page includes discovery, separate access/certificate information, evidence links, relevance, saved roadmap and status controls. Skill-gap analysis links its owned resume/job context into discovery.

## Evidence and limitations

Catalog evidence URLs and review date are stored alongside each entry in [course_catalog.py](../backend/app/data/course_catalog.py). No numeric price is promised. `included` means included with paid enrollment, not a free credential. `mixed` means free/paid options exist, not unrestricted free access. Unknown fields remain explicit. NPTEL archived content does not imply current certificate enrollment. Google lab badges and training paths do not award the separate professional exam certification.

Official pricing evidence includes [Udemy certificate policy](https://support.udemy.com/hc/en-us/articles/14291607637015-Certificates-of-Completion-Frequently-Asked-Questions), [CS50 free and verified certificate options](https://cs50.harvard.edu/python/courses/), [SWAYAM FAQ](https://swayam.gov.in/faq), [Google Skills subscriptions](https://www.skills.google/subscriptions), and [Coursera program FAQ](https://www.coursera.org/professional-certificates/google-it-support).

Ranking uses catalog vocabulary and editorial career-path tags; it is not an LLM recommendation or a hiring prediction. A skill absent from stored evidence is not proof the candidate lacks it. Catalog coverage is intentionally bounded and provider availability requires periodic re-verification.

## Database compatibility

No migration is needed: existing `learning_items` already has a unique `(user_id, normalized_skill, resource_key)` constraint and persistent lifecycle status. Existing rows and working-tree migration changes are preserved. Concurrent saves recover from uniqueness conflicts. No production database was changed.

## Verification

Focused backend learning suite: 18 passed. Initial component suite: 8 passed. Browser verification and further regression results are recorded in [END_TO_END_TEST_RESULTS.md](END_TO_END_TEST_RESULTS.md).
