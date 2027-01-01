# SkillsPulse NZ | 新西兰就业数据分析 · Phase 9

Windows: stop the main program using **Stop SkillsPulse.exe**, then open **SkillsPulse Maintenance.exe**. The independent, authenticated local console reviews pinned snapshots without automatic downloads or activation. A saved exact receipt and explicit typed confirmation are required; backups are retained, and the existing main application can continue independently after maintenance closes. See [maintenance operator guide](docs/PHASE8-MAINTENANCE.md) and [verification](docs/PHASE8-VERIFICATION.md).

Phase 9 adds [two-quarter observed change comparison](docs/PHASE9-OBSERVED-CHANGES.md) and [local evidence-bound threshold watches](docs/PHASE9-WATCH.md). Watches compare already reviewed published observations only; no live feed or background notifications. See [Phase 9 verification](docs/PHASE9-VERIFICATION.md).

## Product overview

A local-first, bilingual labour market explorer with controlled statistical questions, cross-series benchmarks, evidence reports and optional authenticated local AI built from **actual published aggregate data**, with traceable source, licence, revision, and measurement units. Independent prototype, not affiliated with Stats NZ or MBIE.

> Phase 5 corrected Windows listener: the initial candidate could overlap Windows listeners. This increment requires exclusive socket ownership and real authenticated readiness; see [correction](docs/PHASE5-LISTENER-CORRECTION.md).

## Windows portable | Windows 一键运行

Use the complete verified Windows portable folder, not just an EXE. Double-click `SkillsPulse.exe` to open the application, `Stop SkillsPulse.exe` to stop only its local instance. The optional `SkillsPulse AI.exe` requires a separately downloaded, verified model; it falls back to rules if unavailable. See [Windows build/acceptance guide](docs/WINDOWS-PORTABLE.md). Source-only users can run the Python entry point below.

## Run | 使用

Python 3.10+ is required (no Node, hosted API or paid dependency). Unzip the project and run in its folder:

```bash
python -m skillspulse.import_data
python -m skillspulse.server
```

Open **http://127.0.0.1:8765**. The server is intentionally local-only, read-only, and does not upload data. Change port with `--port 8766`. `Ctrl+C` stops it. On Windows, if `python` is not found use `py -3`. The package includes reviewed raw source artifacts and a ready-to-use derived database. Importing again is safe/idempotent. For source code alone, `python -m skillspulse.import_data --download` restores the checked-in, explicitly licensed small data files, and downloads the two reviewed Stats NZ ZIPs from the official source. All source bytes are verified against exact hashes; a new/unexpected file must pass separate review rather than being silently accepted. The full MBIE raw CSV remains inaccessible and is not pretended to be present.

## What's included
- Stats NZ business employment release September 2026: 462 published series, 26,833 observations, 62 quarters, with 2,839 suppression cells explicitly null.
- MBIE report snapshot 2026 Q3: 28 national, regional, industry and occupational **annual percentage changes**, no invented index levels or history.
- Two independently verified Figure.NZ historical MBIE CSVs, ending December 2025: eight occupation and ten regional series; 1,098 values, full 61 quarters per series, base Dec 2010=100.
- Phase 2 adds 51 official Stats NZ HLFS/QES labour market series and 8,085 actual observations; national/region employment and unemployment rates, national/sector/industry average ordinary-time hourly earnings (gross mean). Total 559 series and 36,044 records across five independent release keys (Phase 2 baseline). These values are statistical data observations, **not vacancies or 27,959 jobs**.
- English/Chinese deterministic natural query and downloadable evidence report (no arbitrary SQL; unsupported metrics refuse), supported dimension/metric/adjustment filters, keyword search, historical charts, source trace, exact CSV export, responsive narrow screen. Publisher category names and attribution text remain original English. Comparison shows year-over-year level change; total earnings uses matching four actual quarters. Report snapshot displays no inferred history.

- Phase 3 adds 10 historical industry and 7 broad ANZSCO skill-level indices via CC BY 4.0 Figure.NZ (1,037 actual observations, 2010Q4–2025Q4), bringing the verified total to **576 series / 37,081 observations / seven releases**. Historical index is not an absolute vacancy count, individual skill mention, certification or current-quarter data. Industry label groups are not exact ANZSIC definitions.
- New bilingual benchmark compares 2–6 series of the same release, group, indicator, unit, adjustment and requested quarter with source-linked CSV export. No missing-value backfill or overlapping-group summation. New integrity panel reports total source coverage, suppressions, and database integrity. The reviewed snapshot stage/deep-reconciliation/activate/backup workflow verifies every raw cell before activation.
- Optional actual local Qwen 0.5B inference chooses evidence focus only from verified statistics; exact numbers still come from SQLite. Authentication and schema validation, labelled fallback, no paid API. See [local AI setup](docs/LOCAL-AI.md) and [deployment/refresh](docs/DEPLOYMENT-AND-REFRESH.md).

## Phase 4 changes

- First screen shows four measured national indicators with exact dates, units and direct evidence links. Local diagnostics, bilingual navigation and response/error recovery are clearer on desktop and narrow screens. No statistical scope has been silently broadened.
- The signed, session-bound local evidence export binds the selected focus to its original statistical result; stale or altered evidence is rejected. Source-specific questions disambiguate Stats NZ and MBIE. Source summaries and immutable snapshot query caches help reduce concurrent latency.
- Reviewed data can be rebuilt with backup in one explicit command; a calendar-aware discovery check finds potential official release publication entries but does not accept new unreviewed downloads. The service holds a database lease and rejects an externally changed snapshot until restart.
- Native Windows launchers, isolated portable Python runtime, authenticated localhost reuse and stop, automatic port collision recovery, optional verified local model and safe lifecycle diagnostics. See [Phase 4 verification](docs/PHASE4-VERIFICATION.md).

## Phase 5 decision workflow

Save exact published observations and like-for-like comparisons to a local board (up to 40), recover them after restart or a new localhost port, obtain a source-linked evidence brief and restore a verified JSON backup by explicit merge. The board stores only pinned reference IDs, quarter and evidence digest, no raw questions or AI prompts. Revision conflicts and unavailable pinned sources are marked; no silent update. See [decision workspace](docs/DECISION-WORKSPACE.md) and [Phase 5 verification](docs/PHASE5-VERIFICATION.md). The local single-user workflow is not hosted enterprise authentication; [enterprise pilot plan](docs/ENTERPRISE-DEPLOYMENT-PLAN.md) records security requirements and an isolated synthetic RBAC contract.

## Phase 6 named decision workspaces

Named boards (12 max, 40 pinned items/board), explicit lossless read-only-preview migration from Phase5 v1, distinct user-controlled current board, per-board and all-board backups, source-linked CSV and offline printable HTML. Existing v1 kept byte-for-byte, no hidden migration; new state outside app folder. See [named workspace guide](docs/PHASE6-WORKSPACES.md), [isolated identity pilot](docs/PHASE6-IDENTITY-PILOT.md) and [Phase 6 verification](docs/PHASE6-VERIFICATION.md). The real hosted enterprise customer identity/service remains unimplemented.

## Phase 7 data freshness and reviewed maintenance

First-screen included vintage, explicit read-only official publication metadata checks, persisted status and safe diagnostics; no automatic live data import. Review exact candidate/current source and observation differences plus deterministic SHA receipt, then explicitly activate or rollback from a verified backup while preserving prior/displaced data. Review required at CLI/Python activation; no logical change only rebuild. See [data operations](docs/PHASE7-DATA-OPERATIONS.md), [Phase 7 verification](docs/PHASE7-VERIFICATION.md) and [isolated HTTP tenant pilot](docs/PHASE7-HTTP-TENANT-PILOT.md). Phase7 contains no new statistical releases. The separate real authenticated loopback HTTP experiment uses only synthetic identities; desktop and enterprise production remain separate.

## Test
```bash
python -m unittest discover -s tests -v
# optional browser tests require Playwright and an installed Chromium:
python -m pip install playwright
python -m playwright install chromium
python -m tests.browser_e2e
python -m tests.browser_phase2
python -m tests.browser_phase3
python -m tests.browser_phase4
python -m tests.browser_phase5
python -m tests.browser_phase6
python -m tests.browser_phase7
python -m tests.refresh_cli_phase7
python -m tests.benchmark_phase7
python -m tests.benchmark_phase6
python -m tests.benchmark_phase5
python -m tests.benchmark_phase4
python -m skillspulse.refresh check --deep
```
Set `SKILLSPULSE_CHROMIUM` to an existing Chrome/Chromium executable if desired. Tested actual Chromium and local CPU LLM in the isolated Linux cloud; native Windows launchers and port handling were independently tested on Windows in a staging candidate. Final Windows package/device acceptance is a separate handoff gate; physical phone and organizational deployment remain unverified. Application remains local-only with no organizational identity, multi-user hosting, automatic ingestion of unreviewed new datasets, causal predictions, individual/occupation salary, median hourly pay dataset, or detailed skills tags. The model is optional, not a free-form analyst. No public deployment.

## Source licences and engineering notes
Original/derived public data credits, exact hashes, source scope and permissions are detailed in [DATA-DICTIONARY](docs/DATA-DICTIONARY.md), [glossary](GLOSSARY.md), [ADR](docs/adr/0001-statistical-series-before-ai.md) and [tools workflow](docs/TOOLS-AND-PHASE1.md). Code remains a local private working project; data source licences apply to data, not automatically to the software. The official government marks/graphics are not used.

Phase 1, Phase 2, Phase 3, Phase 4, corrected Phase 5 and Phase 6 are preserved with Git history; this phase is an incremental descendant. See [Phase 2 rollback](docs/PHASE2-ROLLBACK.md) and [supported interactive queries](docs/PHASE2-QUERY.md). The source archive contains public aggregate data; do not re-upload private data.
