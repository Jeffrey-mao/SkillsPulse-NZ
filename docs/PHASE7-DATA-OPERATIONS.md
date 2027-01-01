# Data freshness, reviewed activation and recovery | Phase 7

## Understand the current data first

SkillsPulse NZ contains a locally reviewed statistical snapshot (576 published series / 37,081 observations / seven releases; 2,839 suppressed missing). The newest included quarter is September 2026 and newest included publication date is 8 December 2026; four separately verified historical Figure.NZ views end December 2025. This is **not a live market feed**. No new data were introduced in Phase 7. Each official metric still has its own publication vintage, period, units, source status and original attribution.

The quarterly next-release dates were rechecked on 1 January 2027 from the publishers:

- [MBIE Jobs Online release calendar](https://www.mbie.govt.nz/business-and-employment/employment-and-skills/labour-market-reports-data-and-analysis/jobs-online/release-calendar): December 2026 quarterly report planned **29 January 2027**. The publisher also has monthly products (including a planned December monthly release 18 January); these are outside this product's quarterly scope.
- [Stats NZ Labour market statistics September 2026](https://www.stats.govt.nz/information-releases/labour-market-statistics-september-2026-quarter/): December 2026 release planned **3 February 2027**.
- [Stats NZ Business employment data September 2026](https://www.stats.govt.nz/information-releases/business-employment-data-september-2026-quarter/): December 2026 release planned **11 March 2027**.

Dates are planned, not evidence of publication. No claim that publishers have supplied these future data; only actual reviewed source files may be imported. Calendar checks use UTC date (the NZ release calendar is expressed in NZ local dates, so the check can lag the NZ day boundary). Later calendar definitions must be reviewed when future vintages are added. Official publisher data access blocks are respected, not bypassed.

## Use the application

At the top and in **Data status & updates / 数据状态与更新** the UI shows latest *included* period and publication date, not latest available in the market. Expand the source list to see actual coverage and published dates. Choose **Check official publication status** explicitly: if no dates are due, the app records the local calendar check without publisher requests. If a date is due, it starts one bounded background metadata-only check of fixed approved publisher pages. Access blocked, unavailable, heading mismatch, matching heading without confirmed file, and publication candidate are distinct statuses. A candidate is only a cue for a human to review the publisher, not trusted numerical evidence. No files downloaded, new values, provider charge or automatic activation from the app. If you close the app during a due check, it may not finish/persist; open and check again. Local status refresh never triggers publisher requests.

The status record `source-check-v1.json` is placed in the per-user state directory outside any portable version (Windows `%LOCALAPPDATA%\SkillsPulseNZ`; Linux `$XDG_STATE_HOME/skillspulse-nz` or `~/.local/state/skillspulse-nz`). It stores only snapshot identity, UTC check date, bounded outcome/count metadata. It does not store user names, workspaces, original questions, credential or raw publisher page. An impossible future-dated or damaged record is not overwritten: stop app, preserve it separately and use a new empty state only after checking what was lost. It is advisory, and a check from a different active source digest is not reused. The data and workspaces remain intact.

**Download safe diagnostics** exports JSON with aggregate version and runtime request counters, structural SQLite counts, public source IDs/dates/hashes and metadata check outcomes. It intentionally excludes names, workspace content, raw questions, filenames/paths, tokens, IP addresses and port numbers. It is a support artifact, not proof of deep-source reconciliation or security attestation. Review the export before sharing. A structural SQLite check is not the same as publisher source verification; use deep audit below.

## Reviewed operator maintenance (local manual action, not dashboard button)

Use a disposable/test copy first. Close all SkillsPulse instances and any database writers before preparing a final review or replacing an active snapshot. The running application owns a DB lease and refuses activation instead of allowing a concurrent swap. All candidate/approval paths are explicit; do not put real customer data into the official snapshot.

From the project/app folder with the installed Python executable (Windows portable: `..\runtime\python.exe -B`), use commands such as:

```bash
python -m skillspulse.refresh check --deep
python -m skillspulse.refresh stage --candidate data/candidate.sqlite3
python -m skillspulse.refresh review --candidate data/candidate.sqlite3 --review data/review.json
# Read the exact review JSON. Confirm release dates/scope, revisions and missing values before approval.
python -m skillspulse.refresh activate --candidate data/candidate.sqlite3 --backup data/prior.sqlite3 --review data/review.json
```

`stage` uses reviewed parser and pinned-source SHA only. It preserves existing release history and writes a separate candidate, never activates. `review` is read-only against current/candidate and performs full raw and per-cell official data reconciliation on candidate; outputs exact current and candidate byte SHA, active old/new release IDs, newly added/removed historical releases/series/cells, changed observations under unchanged release identity, compatible active-vintage numeric revisions, null→value/value→null and status/raw-only changes, incompatible measurement cautions and bounded samples. No imputation. `review_sha256` is a deterministic receipt integrity digest, **not an authorization signature**; the operator decides. Receipt output is a new file only. The CLI and Python activation interface require explicit unchanged receipt. Before replacement, recompute review under lease; any stale, altered, invalid or unreviewed candidate, history deletion, or existing backup path is refused. Activation consumes the deliberately reviewed candidate in the same DB directory and stores the current exact bytes in a new unused backup. No remote command execution, arbitrary URLs or swap via browser.

The one-command `rebuild` is only for a no-logical-change reviewed data repair. It now refuses implicit source/vintage changes and keeps the candidate for explicit review instead. New sources (including when the quarterly planned data actually appear) require independent publisher licensing/schema and anchor-value validation, exact pin, parser and tests; metadata discovery never creates such a parser automatically. The current build deliberately knows seven reviewed releases, not an arbitrary future-source ingestion pipeline.

## Recovery and rollback

If activation fails, the old database remains or its exact backup is preserved. Do not remove the only usable database, source or backup. If an older snapshot needs restoration (including unreadable damaged current file), explicitly prepare a **rollback-specific** review using a known-good previously reviewed backup, then preserve the displaced bytes and restore a verified copy:

```bash
python -m skillspulse.refresh review --purpose rollback --candidate data/prior.sqlite3 --review data/rollback-review.json
# Verify review and warning about missing newer history, if applicable.
python -m skillspulse.refresh rollback --candidate data/prior.sqlite3 --backup data/displaced-current.sqlite3 --review data/rollback-review.json
python -m skillspulse.refresh check --deep
```

`rollback` requires an unchanged exact review receipt and independently verifies every release present against its known pinned parser and original raw file. An older reviewed subset is allowed only for **explicit rollback**; complete displaced newer history is preserved as a separate file. Newer workspace evidence refs may then become unresolved until the newer source is reviewed/reactivated, not silently relabelled or erased. Unknown source IDs are refused. If current DB is unreadable, review explicitly states that no diff can be asserted and only rollback is allowed; displaced damaged bytes are still preserved. Source backup itself is never consumed. New unused backup path, no symlink/physical same-file alias, no active SQLite WAL/SHM/journal. Candidate and current hashes checked before and after preservation; copy fsynced and atomic replace; not protection against a malicious same-user writer that ignores leases, nor a power-loss SLA. Reverify restored DB before use. If recovering an older reviewed subset, default `check --deep` expects all seven current parser releases: for a deliberately restored older subset, use `python -m skillspulse.refresh check --deep --reviewed-subset` to verify every retained known release while clearly labelling incomplete current catalogue. Never pretend the missing later releases are available.

Workspace v1, v2 named boards and metadata status are separate from the SQLite source file; no data update or rollback rewrites the board files. Export your workspaces separately and retain all backups. Keep old program versions for rollback. If a source is missing, saved evidence shows no asserted numerical values and imports reject unverifiable evidence.

Release packaging is separate from operator maintenance: the Windows build tool positively allowlists only the current fully reviewed SQLite snapshot and the seven pinned raw source files, performs deep reconciliation before and after copying, and does not recursively copy working `data/`. Local prior/displaced backups, review receipts, diagnostic exports, workspace/check state and unexpected raw uploads never enter the portable data bundle. This is intentionally a checked release snapshot, not a utility for shipping an operator's working directory.
