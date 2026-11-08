# Known issues and blocked acceptance

- **Approved PRD v4 source is unavailable in the repository.** Provide the approved document before claiming full requirements mapping.
- **Default sandbox access to Docker is restricted.** The PostgreSQL verifier was run successfully after authorized access to a separate no-volume PostgreSQL 16 container. The existing Compose database was not modified.
- **Full browser E2E suite is absent.** Component and API tests do not prove the whole candidate/recruiter journey.
- **Production deployment is not configured.** Hosting, TLS, monitoring, persistent private resume storage, backup/restore and secret injection remain open.
- **Existing database migration/adoption is unsupported by the fresh-database runner.** It requires inventory and rehearsal on a restored copy.
- **External provider checks require credentials.** Adzuna and Copilot provider-backed behavior is not verified without configured valid keys and service access.
- **Rate limiting, complete account recovery, token revocation and operational retention policy remain open security work.**
- **Dependency vulnerability scan is pending.** The CI audit job is configured; this local environment lacks `pip-audit` and does not allow installing it from the package registry.
- **DOCX quality checks are structural.** DOCX pagination/visual rendering is not performed by the current diagnostic service.
- **Local Python reports `datetime.utcnow()` deprecation warnings and PyMuPDF's `fitz` compatibility warning.** These warnings do not fail the current tests but should be addressed before runtime upgrades.

See [implementation audit](IMPLEMENTATION_AUDIT.md), [security audit](SECURITY_AUDIT.md) and [deployment guide](DEPLOYMENT_GUIDE.md) for scope and next steps.
