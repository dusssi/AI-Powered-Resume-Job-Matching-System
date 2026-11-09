# Known issues and blocked acceptance

- **Approved PRD v4 source:** Reviewed in full from the user-supplied project document. Requirement mapping is in `PRD_REQUIREMENTS_TRACEABILITY.md`; remaining partial and untested criteria are listed there.
- **Resume Evidence & Trust:** Candidate review, source excerpts/page references, unknown-confidence handling, selected conflict prompts, revisioned corrections and approval gates are implemented and covered by focused automated tests. Pattern extraction can miss or misassociate facts in varied layouts; OCR and broad document-by-document accuracy evaluation are not implemented. Manual accessibility/responsive acceptance remains open.
- **Browser acceptance:** No full browser E2E or viewport matrix is configured. Component/API tests do not prove the complete candidate/recruiter journeys.
- **Production deployment:** Hosting, TLS, monitoring, persistent private resume storage, backup/restore and secret injection remain open.
- **Existing database migration/adoption:** Fresh PostgreSQL 16 migration validation passed in a disposable tmpfs-backed container, including the new evidence tables and ownership checks. Existing database adoption still requires inventory and rehearsal on a restored copy; the project Compose database and volumes were not touched.
- **External providers:** A read-only Adzuna query using configured credentials returned one result. Full search/matching journeys and provider link quality were not manually accepted. Copilot credentials are not configured, so its live provider behavior remains blocked.
- **Security operations:** Rate limiting, complete account recovery, token revocation and an operational retention policy remain open work.
- **Dependency scan:** `python -m pip_audit -r backend/requirements.txt` reported `No known vulnerabilities found`. GitHub Actions must be checked again after the follow-up commit.
- **DOCX quality:** Current DOCX diagnostics are structural; pagination and visual rendering are not performed by the diagnostic service.
- **Runtime warnings:** The full backend suite passes with 573 warnings, including `datetime.utcnow()` deprecations, Starlette's httpx TestClient deprecation and PyMuPDF's `fitz` compatibility warning.

See [implementation audit](IMPLEMENTATION_AUDIT.md), [security audit](SECURITY_AUDIT.md), [PRD traceability](PRD_REQUIREMENTS_TRACEABILITY.md) and [deployment guide](DEPLOYMENT_GUIDE.md) for scope and next steps.
