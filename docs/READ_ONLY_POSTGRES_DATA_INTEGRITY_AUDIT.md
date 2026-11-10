# Read-only PostgreSQL data-integrity audit

## Purpose

The aggregate-only utility backend/scripts/audit_postgres_data_integrity_readonly.py complements the schema metadata audit. It is intended only for a separately restored database copy.

It reports:
- Row counts per non-system base table.
- Orphan-reference counts for every discovered foreign key, including composite keys.
- Constraints that PostgreSQL has not validated.
- Indexes PostgreSQL marks invalid or not ready.

It does not return application row values, candidate information, resume contents, or individual offending records. It performs no DDL or DML. Row counts and FK checks can require full table scans, so use it on a restored copy and expect runtime to depend on database size.

## Safety controls

The tool requires both:
- POSTGRES_DATA_AUDIT_URL
- CAREERMATCH_DATA_AUDIT_EXPECTED_DATABASE

It never falls back to DATABASE_URL. The connected database name must exactly match the expected name. The connection and transaction are read-only; the audit stops if PostgreSQL does not confirm transaction_read_only=on.

The expected database name is a guard against accidental target selection, not a complete remote-host authorization boundary. Use least-privilege credentials and a separately restored database.

## PowerShell

Set the dedicated audit connection string securely. Do not paste credentials into chat or commit them.

~~~powershell
$env:POSTGRES_DATA_AUDIT_URL = "postgresql://<audit-user>:<password>@<host>:5432/<restored_database>"
$env:CAREERMATCH_DATA_AUDIT_EXPECTED_DATABASE = "<restored_database>"

python backend/scripts/audit_postgres_data_integrity_readonly.py --output .\postgres-data-integrity-audit.json

Remove-Item Env:POSTGRES_DATA_AUDIT_URL -ErrorAction SilentlyContinue
Remove-Item Env:CAREERMATCH_DATA_AUDIT_EXPECTED_DATABASE -ErrorAction SilentlyContinue
~~~

Keep the generated report private. Aggregate counts can still reveal internal operational information.

## Interpretation

- A nonzero orphan count indicates referential-integrity problems not prevented by the currently validated constraints, or an intentionally unvalidated FK that needs investigation.
- An unvalidated constraint means PostgreSQL has not verified all existing rows against that constraint.
- An invalid/not-ready index requires investigation before relying on it for query planning or uniqueness enforcement.
- A zero orphan count does not prove all business rules are correct. It only checks discovered FK relationships.
- This tool does not check retention policy, file-system resume objects, semantic matching correctness, role authorization, consent correctness, or all application-level invariants.

The CI workflow runs this audit after applying the migration chain to a fresh disposable PostgreSQL 16 database. That validates the audit utility and the fresh schema; it does not certify the older restored backup or any production database.
