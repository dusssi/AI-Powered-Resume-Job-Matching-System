# Read-only PostgreSQL schema audit

Use `backend/scripts/audit_postgres_schema_readonly.py` to capture a metadata
snapshot from a **restored database copy** before planning schema adoption,
retention, or account-lifecycle work.

The tool requires a dedicated `POSTGRES_AUDIT_URL`; it never falls back to
`DATABASE_URL`. It opens a PostgreSQL connection with
`default_transaction_read_only=on` and also sets the transaction to
`READ ONLY` before querying catalog metadata. If PostgreSQL does not confirm
read-only mode, the audit stops.

The report includes:

- Database name, connected database role, server version, and read-only state.
- Non-system schemas, base tables, columns, types, nullability, defaults, and
  identity metadata.
- Primary-key, unique, foreign-key, check, and exclusion constraint definitions,
  including validation and deferrability metadata.
- A focused foreign-key list and index definitions.
- The `public.schema_migrations` ledger, if present, and SHA-256 comparisons
  against the repository's ordered migration files.

It does **not** query application table contents, inspect uploaded files, alter
schema/data, apply migrations, or decide whether a migration is safe. Catalog
metadata may still reveal internal schema design, so keep the generated report
private and do not commit it to the repository.

## PowerShell

Point the variable only at a separately restored audit copy. Do not paste
credentials into shell history or share the resulting report publicly.

```powershell
$env:POSTGRES_AUDIT_URL = "postgresql://<audit-user>:<password>@<host>:5432/<restored_database>"
python backend/scripts/audit_postgres_schema_readonly.py --output .\postgres-schema-audit.json
Remove-Item Env:POSTGRES_AUDIT_URL
```

To print JSON directly instead, omit `--output`.

Catalog visibility depends on the connected role's privileges. An object
missing from the report may be hidden by insufficient metadata permissions,
not absent from the database. Review the role's visibility before treating
the inventory as complete.

A read-only transaction is a database-side guard, not a substitute for
least-privilege credentials, network controls, a verified backup, or running
against a restored copy. Use an audit role with only the catalog/table
metadata permissions required by your PostgreSQL deployment. Do not use this
report as authorization to run the migration chain against staging or
production.
