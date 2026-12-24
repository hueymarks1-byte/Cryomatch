# V6.5 — PostgreSQL staging preparation
Status: SQL draft saved; PostgreSQL execution and remote staging NOT verified. Do not run against production or an existing schema. V5.2 live demo unchanged. No database or paid service created.

Provider candidate: Supabase Free, 500 MB per project, may pause after a week of low activity, no automatic backups. Source: https://supabase.com/pricing and https://supabase.com/docs/guides/platform/free-project-pausing (checked 2026-12-24). Render Free Postgres expires in 30 days: https://render.com/docs/free. Supabase connection is not available in the current tools. Owner must choose/create a separate Free project in an EU region, review billing/limits, disable unnecessary Data API exposure and retain credentials privately. No real records in this staging project.

## Files
- 001_schema.sql: private synthetic schema, 5 tables, totals view, 6 owner-invoked transactional functions. No browser role grants, no contact data. Explicit transaction locking under default READ COMMITTED isolation is proposed, not proven.
- 002_smoke.sql: sequential scenario, automatic rollback; SQL must be tested on a fresh isolated database first.
- No automatic migrations, no production deployment, no running DB connection. Local SQLite prototypes remain unchanged.

## Staging procedure
1. Create dedicated free staging database with no real records. Verify project plan/region, owner access, TLS and connection details privately. Never paste passwords or connection strings in chat or commit them.
2. Run migration as migration owner in a fresh test database; verify schema is not exposed to browser/API roles. Execute smoke script and confirm rollback leaves empty tables. Use an isolated local Postgres test runner or authorized SQL editor. Fail on any SQL error. Do not grant app access until role design reviewed.
3. Add a dedicated server-side least-privilege app role, validate its grants and negative authorization tests before connecting a staging service. No direct writes from public browser. Replace owner-invoked reference with reviewed service transaction interface; current schema is not suitable for real data.
4. Run separate concurrent-session tests at READ COMMITTED: 4 simultaneous free reservations -> 3 accepted reservations max; same lead across partners -> at most one active; period capacity under contention; withdrawal racing acceptance; duplicate invoice/payment. Handle expected conflicts/retries explicitly. Test rejection releasing reservation. Sequential smoke test does not establish race safety.
5. Connect a PostgreSQL adapter only in synthetic staging, test restarts/redeploys, export/restore, error paths, role isolation and browser UI. Record evidence; no claim of persistent production operation until verified.
6. Keep launch blocked until all V6.4 gates passed and owner explicitly approves production.

Limitations: simplified one-region/service partner, direct fixture insertion, no versioned agreements, authentic consent, audit, outbox, contacts, partial payments, provider role or backup configuration. No real financial transactions. SQL has not been run on PostgreSQL in this environment.
