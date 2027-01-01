# Deployment & data refresh runbook

## Current deployment scope
The included Python HTTP server is intentionally **single-machine loopback only**. This is a reproducible professional prototype, not an internet-facing production service. No user accounts, SSO, multi-tenant isolation, billing, third-party tracking, collection of job applicant information or sensitive data; no public deployment is performed. `GET` statistical requests access read-only SQLite; `POST /api/insight` is the sole bounded inference request, requires single JSON question, rejects cross-origin browser requests and has one local model slot. Content Security Policy, MIME and frame protections are applied. Do not expose the development server, local model port or database directly to the internet.

Before organizational deployment: replace the demo server with hardened WSGI/ASGI production infrastructure and HTTPS reverse proxy, identity/RBAC, tenant isolation where relevant, request limits and observability, secrets management, backups/DR tests, accessibility, licence/provenance review, vulnerability scanning, independent security test and user acceptance. The free local design does not imply commercial hosting is free. A locally controlled enterprise pilot can start with this source snapshot and anonymous aggregate data.

## Offline source quality and update workflow
From the project (Python 3.10+):

```bash
python -m skillspulse.quality --verify-raw
python -m skillspulse.refresh check --deep
```

The first verifies SQLite structure, foreign keys, ranges, date formats, null status, actual raw-file hashes and source metadata. `--deep` independently parses every reviewed raw source and compares all normalized series attributes, every numerical cell, raw text, source status and period to the database. It also returns the next *planned* official release dates. Freshness is not the same as integrity. Nothing automatically infers unpublished future values or mixes source vintages. This build reconciles **576 series / 37,081 observations / 7 releases**, with 2,839 real suppressed cells kept missing.

Stage and activate reviewed data safely:

```bash
python -m skillspulse.refresh stage --candidate data/phase3-candidate.sqlite3
# Review the resulting source audit; stop all app/database processes before activation.
python -m skillspulse.refresh review --candidate data/phase3-candidate.sqlite3 --review data/phase7-review.json
python -m skillspulse.refresh activate --candidate data/phase3-candidate.sqlite3 --backup data/phase3-prior.sqlite3 --review data/phase7-review.json
```

A separate candidate is built from a SQLite database backup; parsing must match pinned reviewed bytes and schema, release history retained, full source reconciliation. Activation requires an unchanged deterministic approval receipt, repeats reconciliation, checks no writer sidecars, saves a new independent backup and atomically swaps the database file. No activation before explicit CLI execution. On Windows the file may be locked by antivirus or database consumers; close them first. To roll back, stop the app, keep both database copies, and restore the prior known-good backup (never overwrite the only copy). `--download-reviewed` only downloads the two missing pinned Stats NZ originals rather than accepting unknown revisions; the historical CSVs and report-derived snapshot are included in the complete archive and checked-in licensed `docs/reviewed-data` files. `python -m skillspulse.import_data --download` reconstructs a source-only clone.

Release calendar verified 1 January 2027: [MBIE Jobs Online quarterly report](https://www.mbie.govt.nz/business-and-employment/employment-and-skills/labour-market-reports-data-and-analysis/jobs-online/release-calendar) Q4 planned 29 Jan, [Stats NZ labour market statistics](https://www.stats.govt.nz/information-releases/labour-market-statistics-september-2026-quarter/) Q4 3 Feb, [Stats NZ business employment data](https://www.stats.govt.nz/information-releases/business-employment-data-september-2026-quarter/) Q4 11 Mar. Dates are planned, subject to publisher change; subsequent releases require acquiring and licensing the actual source, inspecting revision/schema, pinned hash, comparing anchor values and reviewed staged activation. `refresh check` can be run by an operating-system scheduler; it does not silently trust or import new bytes. Fully unattended discovery & review of future release schemas are not implemented. Report attention only when the date is due or a quality check fails; no scraping behind blocked access controls.

## Phase 4 operational improvements

```bash
# Discover whether a due release has a publisher landing-page candidate (read-only).
python -m skillspulse.refresh discover
# Rebuild reviewed data explicitly; stop all app instances before activation.
python -m skillspulse.refresh rebuild --backup data/prior.sqlite3
```

Discovery checks official publisher pages only once due, accepts only known publisher hosts, and records possible publication evidence rather than assuming a planned release date means published data. This is not autonomous ingestion. New release bytes, scope, redistribution terms and schema must be reviewed and pinned before they can enter the importer. Existing published data remain available offline.

The read-only server holds a per-user OS database lease. Reviewed activation holds both current and candidate leases; it fails safely rather than replacing live data. An externally changed database/WAL timestamp or size makes the active snapshot unavailable, requiring normal stop, revalidation and restart; this detects ordinary external changes, not all deliberate filesystem attacks. Immutable per-process aggregate caches have bounded entries and never cache raw user prompts. The local `/api/health` endpoint and dashboard diagnostics return aggregate request counts, failure status and uptime; no raw prompts, IP addresses, tokens or per-person analytics are persisted. Lifecycle diagnostics on desktop are bounded and do not include personal file paths. Service remains localhost-only; organization identity, encryption at rest and independent deployment security are separate future requirements.

Phase 5 adds a separate local workspace reference document with explicit mutation only (`POST /api/workspace`), strict data contract and session token. The official source database remains read-only while the service is running. See [workspace recovery and privacy](DECISION-WORKSPACE.md) and [enterprise pilot authorization plan](ENTERPRISE-DEPLOYMENT-PLAN.md). No actual hosted deployment or identity integration.

Phase 6: new per-user v2 catalog supports 12 named boards, explicit legacy preview/migration that preserves v1 bytes, selection-specific optimistic revisions, whole-catalog verified backup and source-linked CSV/printable HTML. Existing v1 remains independent; close old installation before migrating and never use old/new writer processes together. No organizational data/customer deployment. Actual RS256 synthetic in-process identity/tenant experiment is test-only, excluded from portable service; see [pilot evidence](PHASE6-IDENTITY-PILOT.md).

Phase 7: [data operations and recovery](PHASE7-DATA-OPERATIONS.md) supersedes the original no-receipt activation procedure. Review diffs, explicit receipt-gated activation/rollback, no-logical-change rebuild, source status and safe diagnostics are available. No new release ingested; valid earlier subset recovery is explicit and preserves displaced full history. The isolated synthetic HTTP pilot remains test-only, not public or a production service: [HTTP tenant pilot](PHASE7-HTTP-TENANT-PILOT.md).
