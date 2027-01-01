# Enterprise pilot security/deployment design (not deployed)

## Product and measurable outcomes

For a regional workforce or business analyst: answer a decision question, compare only statistically comparable data, save an exact evidence view, return after restart, export a human-readable decision brief and verify/restore a backup. Phase 5 addresses this named workflow. A single-company or multi-company hosted pilot may be valuable if governance requirements are known; passing local tests does not make the prototype production-ready.

## Threat boundaries

| Risk | Phase 5 desktop protection | Required hosted pilot gate |
|---|---|---|
| Unauthorized person or tenant reads planning selections | Local OS account boundary, same-origin/Host + CSRF, no public listener | Organizational OIDC/SSO with verified issuer/audience/expiry/signature, tenant membership from authoritative store, per-resource deny-by-default authorization, session revocation |
| Forged or stale data shown/exported | Pinned source, explicit quarter, SHA re-derived, display proof and revision checks; no unreviewed data ingest | Immutable release versions, signed/provenance metadata, independently audited data quality and audit trails |
| Concurrent modification/rollback | Optimistic revisions, OS lease, atomic save; local backups | Database transactions, per-tenant isolation policy and query scoping, optimistic revision and idempotency; tested multi-instance races |
| Accidental disclosure in exports | Minimal explicit references, licensed aggregate values, no raw questions or tokens; user controls backup | Permission-sensitive export, audit event for export/share, classification, retention/deletion policy, user notice and actual testing |
| Data loss | Backup import/merge verified by digest; corrupted file not overwritten; reviewed snapshot backup | Encrypted managed backups, tested restore and disaster recovery, retention, ownership controls, operational escalation |
| Service availability and abuse | Bounded workers, local metrics, authenticated stop, queue limit, no paid/remote model | TLS reverse proxy, hardened framework, request/rate limits, independent security review, monitoring and error budgets, model job limits and failure fallbacks |
| Third-party or statistical licensing risk | Documented reviewed data licences and citations | Redistribution audit before release; datasets/version usage and publisher attribution review; do not scrape controlled sources |

## Identity and authorization contract

Do not implement password storage or direct public authentication in the prototype. In a separate pilot service, use organization's OIDC provider, verify credentials/session on each request, resolve trusted identity server-side, derive organization ID and membership from authenticated subject, never trust client-supplied tenant IDs or roles. Separate roles viewer, analyst, manager and organization administrator. Board owner or explicitly shared subject may read; analyst/manager may export verified board only with authorized membership; only owner editor may modify/delete/share. Administrative membership control is not implicit board read access. Cross-organization access defaults to deny, including repeated local IDs. The product team should confirm the role/course matrix with actual stakeholders before deploying.

`experiments/rbac_policy.py` is an isolated policy **contract prototype**, with synthetic actors and no networking, real customer data, login, token issuance, middleware or tenant store. `tests/test_enterprise_policy_phase5.py` verifies unauthenticated/cross-org denial, allowed owner operations, restricted shared manager/viewer, and admin separation. It does not prove hosted application authorization. It is explicitly excluded from the portable runtime, which remains single-user localhost.

## Phased production acceptance

- Confirm one target organization and its real decision task, dataset coverage, accessibility requirements, records classification, privacy, hosting/residency, expected concurrency and ownership. No customer contacts, public publication, paid resources or organization deployment without separate authorization.
- Build a separate private isolated service using reviewed dependency lock, maintained production framework/reverse proxy, TLS/OIDC, protected secrets, tenant DB schema and per-resource authorization; validate request input, tenancy and actual bearer/session handling at every boundary. Run integration tests with synthetic tenant accounts, two processes, denied direct-object references, tampered tokens, stale memberships, export permission and recovery. No production secrets in repo.
- Run threat model and independent security/accessibility review (keyboard, screen readers, contrast, locale, error recovery), dependency audit and controlled pilot UAT. Instrument aggregate diagnostics without raw questions or personally identifying data. Demonstrate backup/restore and incident handling and load on agreed hardware, define SLA only after verified measurement.
- Final deployment requires owner approval, organization sign-off, documented data stewardship, known-good rollback, secure release and operations support. No claim of enterprise production readiness until these are demonstrated. Current Windows portable builds are unsigned, local prototype candidates only.
