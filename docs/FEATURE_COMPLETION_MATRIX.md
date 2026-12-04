# CareerMatch AI — Feature Completion Matrix

Baseline: develop commit f56e9ce6973617a9256c11766128e7b16320fd03. P = partial; N = not implemented in inspected baseline; B = blocked/unverified.

| Requirement | Status | Acceptance evidence still needed |
|---|---:|---|
| FR-01 Auth/ownership | P | Candidate/recruiter RBAC matrix, cross-user tests, Supabase staging smoke test |
| FR-02 Resume ingestion/review | P | Type/size/content tests, extracted-fact review, uncertainty/provenance |
| FR-03 Automatic resume draft | N | Existing-resume-to-first-draft E2E |
| FR-04 Truthful tailoring | N | Unsupported claim rejection and source consistency tests |
| FR-05 ATS layout | N | DOCX/PDF layout and extraction validation |
| FR-06 Preview/provenance/approval | N | Before/after review and approval-state tests |
| FR-07 Multiple variants | N | Independent variants and immutable source tests |
| FR-08 Export | N | Valid selectable-text DOCX/PDF re-import tests |
| FR-09 Matching | P | 70/30 consistency and explainability tests |
| FR-10 Skill gap | P | No-profile/no-skills/foreign-ID/partial-skill tests |
| FR-11 Learning resources | P | Verified links, gap mapping, unknown metadata handling |
| FR-12 Resume history | P | Success/empty/401/network/malformed/retry tests |
| FR-13 Multi-domain discovery | P | Domain filters and provider failure vs no-results tests |
| FR-14 Persistence | P | PostgreSQL migration and source/variant isolation tests |
| FR-15 API/UI resilience | P | Timeout, non-JSON, validation, expired-session and DB-failure tests |
| FR-16 Privacy/security | P | RBAC, protected files, rate limits, cross-user tests, secret scan |
| Applications table/Kanban | N | Same persisted records in both views |
| Recruiter workspace | P | Requisition CRUD, consent, decision history, blind-hiring tests |
| Analytics | B | Real records with documented cohorts/windows/definitions |
| Stitch responsive system | P | 1440/1280/768/390 and accessibility evidence |
| Career Copilot | P | PR #27 merged, migration tested, configured provider smoke test |

A partial or blocked status is not a completion claim. Code presence alone does not satisfy acceptance.