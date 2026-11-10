# PostgreSQL backup and restore procedure

## Purpose and safety boundary

This procedure creates a verified PostgreSQL backup and restores it into a **new disposable database** for schema reconciliation and migration rehearsal.

It must not overwrite or reset:
- The existing project PostgreSQL container or postgres_data volume.
- The isolated careermatch-audit-postgres container or careermatch-audit-data volume already used for the earlier report.
- Any staging or production database.

Never use pg_restore --clean, DROP DATABASE, docker volume rm, docker compose down -v, or a restore destination containing user data.

## Existing evidence

The earlier audit used a separately restored local database:
- Container: careermatch-audit-postgres
- Volume: careermatch-audit-data
- Host port: 5545
- Database: careermatch_audit
- PostgreSQL: 16.15
- Audit transaction: read-only confirmed

The earlier source backup was reported at E:\CareerMatchBackup\resume_match_fixed.dump. Its recency relative to later application and consent migrations has not been established. Do not treat it as the newest target backup without checking provenance.

## 1. Capture a source backup

Run in trusted Windows PowerShell with PostgreSQL client tools installed. Use an approved source connection string from a protected environment variable or password manager. Do not commit credentials or paste them into chat.

~~~powershell
$backupDir = "E:\CareerMatchBackup\verified"
New-Item -ItemType Directory -Force -Path $backupDir | Out-Null

# Set this securely for the explicitly approved source database.
# Do not reuse the audit-copy connection string by accident.
if (-not $env:CAREERMATCH_SOURCE_DATABASE_URL) {
    throw "Set CAREERMATCH_SOURCE_DATABASE_URL to the approved source database."
}

$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$dump = Join-Path $backupDir "careermatch-$stamp.dump"

pg_dump --format=custom --no-owner --no-acl --file $dump $env:CAREERMATCH_SOURCE_DATABASE_URL
if ($LASTEXITCODE -ne 0) { throw "pg_dump failed; do not proceed." }

pg_restore --list $dump | Out-File "$dump.toc.txt" -Encoding utf8
if ($LASTEXITCODE -ne 0) { throw "Backup archive verification failed." }

Get-FileHash $dump -Algorithm SHA256
Get-Item $dump | Select-Object FullName, Length, LastWriteTimeUtc
~~~

A file existing is not enough to verify a backup. Keep the SHA-256 output and confirm pg_restore --list can read the archive.

Clear the source URL after use:

~~~powershell
Remove-Item Env:CAREERMATCH_SOURCE_DATABASE_URL -ErrorAction SilentlyContinue
~~~

## 2. Restore into a newly created disposable database

Use a separate PostgreSQL instance/container or a known disposable local instance. Confirm host, port and container before creating anything. Never point this at the project's persistent development database.

Example for the dedicated disposable PostgreSQL container already used for audit on port 5545:

~~~powershell
$container = "careermatch-audit-postgres"
$database = "careermatch_reconcile_YYYYMMDD"
$dump = "E:\CareerMatchBackup\verified\careermatch-YYYYMMDD-HHMMSS.dump"

# Verify the exact target instance first.
docker ps --filter "name=$container"
docker port $container

# Create a new database only. This must fail if the name already exists.
docker exec $container createdb -U postgres $database
if ($LASTEXITCODE -ne 0) { throw "Could not create a new disposable database." }

# Copy the archive into the container's temporary filesystem.
docker cp $dump "$($container):/tmp/careermatch-source.dump"
if ($LASTEXITCODE -ne 0) { throw "Could not copy the archive." }

# Restore without cleaning, dropping, or recreating objects.
docker exec $container pg_restore --exit-on-error --no-owner --no-acl -U postgres -d $database /tmp/careermatch-source.dump
if ($LASTEXITCODE -ne 0) { throw "Restore failed. Preserve logs and investigate the disposable target." }
~~~

Replace date placeholders with a new unique database name and exact dump path. Do not reuse careermatch_audit or any existing database name. If the selected container is not the dedicated disposable instance, stop. Do not remove the existing audit container or volume after the rehearsal.

## 3. Validate the restored copy

- Run the read-only schema audit with POSTGRES_AUDIT_URL explicitly targeting the newly restored database.
- Confirm the audit reports transaction_read_only=on.
- Capture table/column/constraint/index counts and migration-ledger status.
- Run data-integrity checks only against this isolated copy.
- Compare key row counts and representative non-sensitive invariants before and after any rehearsed migration.
- Never export application row contents into public logs or repository artifacts.

## 4. Preserve evidence and recoverability

Store in a restricted backup location:
- Original custom-format dump.
- SHA-256 checksum.
- Dump TOC listing.
- Source database identifier (not credentials), capture time and PostgreSQL version.
- Restore logs and target database name.
- Pre/post schema audit reports.
- Rehearsal SQL and test results.

Keep the original backup immutable. A failed rehearsal should be discarded only by removing its uniquely named disposable database after confirming its identity and preserving evidence. Do not delete existing audit resources or the project database as cleanup.

## 5. Restore to a real environment

A production/staging restore is a separate, explicitly approved operation requiring:
- Confirmed environment owner and target host/database.
- Maintenance window and application write freeze.
- Fresh verified backup.
- Documented data-loss/recovery-point expectations.
- Reviewed restore plan and credentials.
- Smoke tests and owner sign-off.

This document does not authorize a production restore or migration.
