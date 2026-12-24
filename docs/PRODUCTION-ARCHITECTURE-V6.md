# CryoMatch V6.0 — Production Architecture (design proposal)
Date: 2026-12-24. Status: architecture only; no live intake, database, migrations or paid services activated. CryoMatch is the only pilot. Do not copy real data or secrets into this public repository.

## Decision
Keep the public static V4.0 website and protected V5.2 Control Center unchanged until partner validation. All existing demo figures and test partners remain synthetic. Use a single PostgreSQL database for a future server-side application, not browser storage or the Render local filesystem. Choose a provider only after verifying its current costs, region, processing terms, backup/restore and security options. No purchase authorized.
- Render Free web service: filesystem ephemeral, no persistent disk, idle sleep. Free Postgres expires in 30 days; unsuitable for persistent commercial data. https://render.com/docs/free
- Supabase Free: 500 MB per project, low-activity pause after approximately a week, no automatic daily backups. Candidate for synthetic staging only, not a production availability promise. https://supabase.com/pricing ; https://supabase.com/docs/guides/platform/free-project-pausing ; https://supabase.com/kb/faqs/platform/free-plan-backups
- Paid managed Postgres: assess a small EU-region database and paid app service only after the pilot has credible partners and a budget. Render pricing example is $7/mo web service, $6/mo PostgreSQL compute plus storage, usage and tax if applicable; no quote or commitment. https://render.com/hosting/postgresql
- No database account, credentials, DNS, billing or production connections created.

## Target topology
Public browser -> HTTPS public intake endpoint -> validated server-side transaction -> private Postgres
Admin browser -> authenticated admin application -> authorized API -> private Postgres
Admin-reviewed allocation -> bounded outbound worker -> only specifically approved partner -> acceptance/rejection
Accepted billable allocation -> invoice ledger -> reconciled payment
Research radar remains separate from customer data. No direct public browser database access. No real data in GitHub or the existing localStorage simulator.

## Core entities (proposed, no migration applied)
| Entity | Purpose | Important invariants |
|---|---|---|
| partner | business account, onboarding state, enabled flag | explicit pilot/paid terms; prospect is not an active partner |
| partner_service | service, regions, capacity | capacity scoped to defined period and service; no match outside approved scope |
| partner_terms | immutable versioned agreement | fee in integer cents, currency EUR, pilot quota, allocation/exclusivity, dispute/acceptance rules, explicit acceptance timestamp |
| lead | UUID, service, region, planning, scope, qualification state | validated inputs; no free-form sensitive data or uploads initially; idempotency key |
| lead_contact | minimal name and one contact channel, restricted access | one-to-one with lead; deletion independent from necessary finance records; no contact data in logs |
| sharing_permission | purpose, notice version, scope of recipients, recorded action, withdrawal | block sharing if permission/appropriate lawful basis not established; check again immediately before dispatch |
| allocation | lead + partner + terms version, lifecycle, fee snapshot | uniqueness, explicit exclusivity check; transactional capacity and pilot-quota reservation; idempotent retry |
| invoice_item | allocation, amount, invoice reference, settlement state | unique allocation for charge; no charge on free/invalid lead; adjustments separate, not overwritten |
| payment | reference, amount, received timestamp, reconciliation | acceptance is not payment; payment can cover multiple items via reconciliation table |
| audit_event | event type, actor ID, entity ID, timestamp, outcome | append-only under ordinary app role, exclude contact values/secrets; controlled retention |
| outbox | approved dispatch task, idempotency key, retry and state | authorize at send time, never silently send to another partner |

## State transitions
Lead: received -> under_review -> qualified OR blocked -> closed. Qualification is distinct from allocation.
Partner: prospect -> interested -> terms_accepted -> pilot -> evaluation -> paid_active OR stopped. Explicit paid terms are a separate step, never automatic.
Allocation: proposed -> reserved -> offered -> accepted OR rejected/expired/cancelled. Rejected/expired/cancelled allocations release unused capacity and pilot reservations. Once accepted, free count or charge is committed atomically. Allow new allocation only after checking exclusivity, consent, contractual scope and prior allocations. Maintain unique idempotency keys; do not silently reassign after acceptance.
Payment: not_invoiced -> invoiced -> partially_paid/paid OR disputed/credited. Revenue, invoiced amount, cash received and VAT are separate metrics.

## Security and privacy release gates
1. Keep test and production environments separate; live intake off by default. Replace prototype Basic Auth for production with individually attributable accounts, MFA, secure session cookies, CSRF protection, access control and brute-force/rate limits. Rotate any credentials shared in a chat; never request or record their values.
2. TLS, secrets only in server environment or secrets manager, least-privilege app roles; database network restrictions where available. If Supabase is chosen, disable unnecessary Data API exposure and enforce appropriate RLS/permissions; never expose privileged keys. Review outbound delivery and storage privileges.
3. Validate request schemas and size server-side; parameterized SQL, transaction locks/constraints, CSRF where relevant, anti-spam, idempotency, generic errors. No file uploads initially. No public admin routes without authentication. No request-body/PII logging.
4. Determine controller/processor and independent/joint controller relationships; document lawful bases per purpose and transparent recipients, retention, rights and withdrawals. Obtain required processing agreements; assess transfers and subprocessors, not just hosting region. Draft limited retention policy and legal/accounting exceptions; exact durations require review. https://autoriteitpersoonsgegevens.nl/themas/basis-avg/avg-algemeen/verwerkersovereenkomst/
5. Verify backup schedule, encrypted access, restoration and deletion procedures; incident response and data breach reporting process. No real data until restore tested and minimum reliability accepted.
6. Business readiness: verify trade name/brand, business registration/accounting as applicable, terms, privacy notice, partner agreement, legal outreach channels, and owner approval of spending. Confirm actual partners and fees. No indexing or collection until go/no-go.
7. Accessibility/mobile/browser tests and security review. Current prototype source tests and Render deploy are not production security certification.

## Migration steps
A. Synthetic local integration prototype: add schema migrations, repository/service layer, seed synthetic data and transactional tests; no remote database needed.
B. Provision separate synthetic staging database only after owner selects provider; confirm limits and no unintended charges. Use random test records; test migrations, rollback strategy, duplicate prevention, permission withdrawal, capacity race, free quota race, acceptance vs payment, authorization, deletion, restore, restart persistence.
C. Connect existing dashboard modules to staging API incrementally; preserve original demo while testing. Partner Intelligence remains source research; onboarding owns approved partner terms; Lead Engine owns allocations; Revenue owns projections separately from actual ledger; SEO/Market Gap remains aggregate/research. Do not migrate demo amounts into real ledger.
D. Launch readiness review with partner evidence, signed/accepted terms, privacy and security checks, business readiness and approved budget. Only then create production resources, empty verified database, enable public form and indexing as separate explicit decisions.
E. Limited manual pilot: manually review each request and allocation, no automatic customer-to-partner distribution initially. Track conversion, accepted lead, disputes, invoice, cash and cost independently. Evaluate after first paid lead before expansion.

## Acceptance tests (to implement; not executed)
- Unauthenticated admin denied; partner cannot view another partner's allocation.
- No valid sharing basis / withdrawn permission -> no dispatch; no spam/duplicate charge.
- Concurrent requests cannot overbook capacity or consume fourth free accepted lead; no automatic paid phase.
- Accepted lead does not count as cash; repeated invoice/payment event cannot double count; disputed charge remains distinct.
- Backup restore, server restart and redeploy preserve authorized staging data; deletion handles contact data and necessary retained accounting records.
- Public form fails safely on backend outage; no false success messages.
- Tests use synthetic data only. Production requires separate browser, security and recovery verification.

## Next decision
Build local synthetic schema and integration tests first; no additional dashboard tabs, no purchase, no partner contact, no activation of real intake. Production migration requires explicit release decision.
