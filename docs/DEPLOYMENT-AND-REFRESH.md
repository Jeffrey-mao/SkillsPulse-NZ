# Deployment & data refresh runbook

## Current deployment scope
The included Python HTTP server is intentionally **single-machine loopback only**. This is a reproducible professional prototype, not an internet-facing production service. No user accounts, SSO, multi-tenant isolation, billing, third-party tracking, collection of job applicant information or sensitive data; no public deployment is performed. `GET` requests access read-only SQLite; `POST /api/insight` is the sole bounded inference request, requires single JSON question, rejects cross-origin browser requests and has one local model slot. Content Security Policy, MIME and frame protections are applied. Do not expose the development server, local model port or database directly to the internet.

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
python -m skillspulse.refresh activate --candidate data/phase3-candidate.sqlite3 --backup data/phase3-prior.sqlite3
```

A separate candidate is built from a SQLite database backup; parsing must match pinned reviewed bytes and schema, release history retained, full source reconciliation. Activation repeats reconciliation, checks no writer sidecars, saves a new independent backup and atomically swaps the database file. No activation before explicit CLI execution. On Windows the file may be locked by antivirus or database consumers; close them first. To roll back, stop the app, keep both database copies, and restore the prior known-good backup (never overwrite the only copy). `--download-reviewed` only downloads the two missing pinned Stats NZ originals rather than accepting unknown revisions; the historical CSVs and report-derived snapshot are included in the complete archive and checked-in licensed `docs/reviewed-data` files. `python -m skillspulse.import_data --download` reconstructs a source-only clone.

Release calendar verified 1 January 2027: [MBIE Jobs Online quarterly report](https://www.mbie.govt.nz/business-and-employment/employment-and-skills/labour-market-reports-data-and-analysis/jobs-online/release-calendar) Q4 planned 29 Jan, [Stats NZ labour market statistics](https://www.stats.govt.nz/information-releases/labour-market-statistics-september-2026-quarter/) Q4 3 Feb, [Stats NZ business employment data](https://www.stats.govt.nz/information-releases/business-employment-data-september-2026-quarter/) Q4 11 Mar. Dates are planned, subject to publisher change; subsequent releases require acquiring and licensing the actual source, inspecting revision/schema, pinned hash, comparing anchor values and reviewed staged activation. `refresh check` can be run by an operating-system scheduler; it does not silently trust or import new bytes. Fully unattended discovery & review of future release schemas are not implemented. Report attention only when the date is due or a quality check fails; no scraping behind blocked access controls.
