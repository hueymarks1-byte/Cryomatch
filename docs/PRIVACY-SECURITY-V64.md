# CryoMatch V6.4 — Privacy & Production Security
24 December 2026 | design review and release checklist | NO GO for real intake.
This document contains only project design, no personal data or credentials. Public repository. Existing V4.0 public demo, V5.2 control dashboard and local V6.1–V6.3 prototypes remain unchanged. No paid services, account creation, database provisioning or live processing authorized.

## Review findings
Reviewed production architecture V6, local API and dashboard documentation and control/server.py. Current dashboard uses a shared Basic Auth credential, has no MFA or individual accounts, and denies writes. Its CSP blocks network connections and form actions. Public health and allowlisted media routes are intentional. The local API is loopback-only, uses synthetic IDs, bounded allowlisted JSON, role tokens, and SQLite. Local dashboard uses temporary data, local Basic Auth and CSRF tokens. These are prototype safeguards, not production authentication or privacy assurance. Public demo hosting may process technical request metadata. Public source files must never contain real leads, contacts, logs, database backups or secrets. Rotate any credentials previously disclosed in a chat. No live security testing or new code tests performed in V6.4.

## Proposed processing register (draft; verify before release)
| Processing | Minimum fields | Proposed legal basis to assess | Recipients | Proposed retention |
|---|---|---|---|---|
| Quote intake | business/contact name if necessary, one contact channel, service, broad region, scope, planning | contract/precontractual steps requested by individual where applicable; otherwise assess legitimate interests for business contacts | authorized intake staff; contracted hosting processor | incomplete/rejected: 30 days; closed: 90 days |
| Partner referral | necessary request and contact details, recorded recipient and permission scope | assess lawful basis; proposed optional specific informed consent for named referral, not assumed from submitting form | only selected, approved partner | review after closure; restrict further access |
| Partner administration | business details, authorized representative, accepted terms, capacity, price | contract where applicable or assessed legitimate interest | authorized staff and service providers | contract term plus justified dispute/accounting period |
| Accounting | invoice identifiers, necessary billing data, settlement references | statutory accounting obligations where applicable | accountant, relevant authorities, approved service providers | applicable statutory period; confirm with accountant |
| Security/rights | minimal access metadata, event type, rights request and outcome | assess legitimate interests and legal obligations | authorized security/privacy staff and appropriate authorities | logs 30 days as initial proposal; rights records justified separately |
All durations are draft policy choices, not statutory defaults. Validate necessity, deletion schedules and legal holds. No ID copies, special-category data, uploaded photos, unrestricted text or marketing tracking for the initial pilot. Do not copy real data to AI tools or public repository. Determine actual data controller details, processor/subprocessor terms, hosting locations and international transfers. Determine whether each partner is an independent controller, joint controller or processor based on actual responsibilities; do not assume one role. Written processor agreements where required. DPIA and DPO necessity screening, with documented decision.

## Draft privacy notice — NOT FOR PUBLICATION until placeholders verified
[Legal entity/controller, business address and privacy contact] operates CryoMatch as an intermediary. We use the information needed to evaluate your request and, where a valid basis applies, connect you with selected providers. Before sharing, we identify the intended recipient(s) and explain what will be shared. Our purposes and legal bases are [verified per processing purpose]. You may decline optional referral and request withdrawal of consent for future sharing, where consent is the basis. Withdrawal does not invalidate previous lawful processing. Providers' own quote handling may be subject to their own privacy notices. Hosting and other service providers are [verified list, roles and transfer safeguards]. Data are retained for [approved durations and exceptions]. You may request access, correction, erasure, restriction, portability or object where applicable, and complain to the Autoriteit Persoonsgegevens. Contact [verified address]. No marketing or automated decisions with legal or similarly significant effect in initial pilot. Last update [date]. Show applicable notice before collection; retain notice version and evidence. Do not publish while placeholders remain.

## Threats and safeguards
- Unauthorized admin/partner access: individual identities, MFA, least privilege, server-side authorization on every object, revocation tests, session expiry, secure HttpOnly SameSite cookies, CSRF, rate limits; do not put database or service-role credentials in browser.
- Wrong recipient or withdrawn permission: manual review, named-recipient verification, purpose and permission record, check again at dispatch, transaction/idempotency and scoped outbox. No automatic external dispatch initially.
- SQL injection and duplicate/financial errors: parameterized SQL, constraints and transactional locking under PostgreSQL, immutable accepted terms, cents, invoice/payment separation and reconciliation. Test concurrency under PostgreSQL.
- Data exposure in logs/backups: minimize fields, restricted contact store, no PII request logging, private encrypted backups, least-privilege DB and role restrictions, secure secrets, avoid shared test/production accounts, dependency updates.
- Unavailability: proposed recovery target RPO 24h/RTO 8h for small pilot, subject to approval and actual restore test. Ensure failed requests cannot appear successful. Reconcile invoices and payments after restore.
- Abuse: body size, validated schema, rate limits, spam review and abuse monitoring; no uploads at launch.

## Incident and rights runbook
Suspend public intake and outbound sharing where needed; revoke compromised access; preserve minimal evidence in restricted storage; assess affected data, people and impact; document all personal data breaches. Notify AP without undue delay and where feasible within 72 hours of awareness when required, notify affected people without undue delay where high risk requires it. Record decisions and restore safely; test before reopening. Rights requests: verify identity proportionately; locate data, apply relevant rights and lawful exceptions, coordinate recipients when required; normally respond within one month under AVG, document any permitted extension. No real data in public issue tracker.

## Release gates — all production gates OPEN, no-go
G1 Controller/contact, lawful basis and notice approved.
G2 Provider terms, DPA/transfer assessment and partner data-sharing agreement reviewed.
G3 Data minimization, retention/deletion, rights and DPIA/DPO screening verified.
G4 Managed PostgreSQL staging schema, least privilege and concurrency tests passed.
G5 Individual identity/MFA, authorization isolation, abuse prevention and security review passed.
G6 Backup restore and incident drill passed.
G7 Actual partner interest, terms, fees and capacity validated; commercial/business readiness confirmed privately.
G8 End-to-end browser, failure, accessibility and security tests in staging passed.
G9 Budget, provider and explicit owner approval for production; empty production database with no synthetic seed.
G10 Separate approval to enable public intake, dispatch and indexability; controlled manual pilot.
No automatic release on elapsed dates. Do not claim AVG compliance. Keep public demo explicitly non-commercial and noindex pending decision.

## Sources consulted (24 Dec 2026)
- AP ground bases: https://autoriteitpersoonsgegevens.nl/nl/onderwerpen/avg-voor-het-mkb/stap-2-bepaal-u-deze-gegevens-mag-gebruiken
- AP sharing: https://autoriteitpersoonsgegevens.nl/nl/over-privacy/persoonsgegevens/verstrekken-van-persoonsgegevens
- AP retention: https://autoriteitpersoonsgegevens.nl/nl/over-privacy/persoonsgegevens/bewaren-van-persoonsgegevens
- AP processors: https://autoriteitpersoonsgegevens.nl/themas/basis-avg/avg-algemeen/verwerkersovereenkomst/
- AP accountability: https://autoriteitpersoonsgegevens.nl/themas/basis-avg/avg-algemeen/verantwoordingsplicht
- AP information: https://autoriteitpersoonsgegevens.nl/themas/basis-avg/privacyrechten-avg/recht-op-informatie
- AP DPIA: https://autoriteitpersoonsgegevens.nl/nl/zelf-doen/data-protection-impact-assessment-dpia
- AP breach: https://autoriteitpersoonsgegevens.nl/themas/beveiliging/datalekken/zo-meldt-u-een-datalek
- NCSC access: https://www.ncsc.nl/basisprincipes/basisprincipe-4-beheer-toegang-tot-data-en-diensten
- NCSC backup restore: https://www.ncsc.nl/back-up/hoe-test-ik-een-back-up
- NCSC incident plan: https://www.ncsc.nl/incidenten-en-herstellen/incident-response-plan
Next step: PostgreSQL-specific migration and test plan, then separate synthetic staging if approved. No paid purchases or live intake.
