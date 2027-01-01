# Phase 8 comparison: published quarters and display-bound CSV

## Analyst workflow

1. In the source/filter controls choose one reviewed release, group, metric and adjustment; choose 2–6 series. The comparison section looks up the actual overlap of published observation **records** for those series in that release. It offers only these common quarters in the native keyboard-accessible dropdown, including a latest-common option. A published record may still be suppressed or missing; this is not an assertion of numeric coverage or live publication.
2. Select a listed quarter or continue to type the exact quarter manually (e.g. `2025-Q4`). Choosing or editing a period invalidates the older displayed result/export until Compare is pressed again. Manual requests outside the common published quarters remain explicit rather than silently falling back; the result explains why incomplete figures should not be compared. The user can return to the latest common period.
3. The result states **numeric values / selected** separately from **published observation records / selected**. The coverage classifications are complete, partial, no numeric values, not common, and no common quarter. A suppressed value remains blank; zero, when really published, remains zero. Historical index warnings and exact source vintage remain visible. Saving to a decision workspace continues to require a common published quarter. The receipt for previously saved workspace evidence is unchanged from Phase 7.

## Exact CSV evidence

The dashboard binds the download to the displayed comparison using the exact resolved quarter and SHA-256 digest of the returned canonical comparison. The CSV endpoint recalculates the comparison under the same active reviewed snapshot, refuses a mismatched or malformed digest with HTTP 409, and never silently substitutes a different quarter or reordered series. A stale or failed download displays an explicit retry explanation. A digest-bound request must include the resolved quarter.

The original CSV columns/order remain compatible, with new appended fields:

- release ID, published date, statistical group, source filename and download URL;
- comparison evidence SHA-256 and `export_verification` status:
  - `matched_display` for a supplied, verified displayed-result digest;
  - `unbound_recomputed` for backward-compatible direct requests without a digest (not claimed to match an earlier UI display);
- comparison coverage classification, selected/published/numeric counts;
- exact source series caveat, coverage explanation and interpretation warning in both English and Chinese.

The existing official-source SHA-256 remains separate from the display-result digest. The latter demonstrates equality with the local recomputed comparison, **not** a digital signature by the publisher, live update, independent certification, or proof against arbitrary locally tampered software. No user queries, workspace titles or credentials are added to these comparison exports. Source text cells beginning with spreadsheet formula markers are neutralized; actual numeric negative values are retained as numbers and missing values as empty cells. As with any spreadsheet export, consumers should open untrusted files with appropriate safe handling.

## Local test evidence

Run in the project root:

```sh
python -m unittest tests.test_compare_evidence_phase8 -v
SKILLSPULSE_CHROMIUM=/path/to/chrome-headless-shell python -m tests.browser_compare_phase8
```

Executed tests: **7/7 unit/API tests** and **7/7 real Chromium browser groups**, zero page JavaScript errors and zero observed external browser requests. Real browser coverage includes selecting a common historical quarter before comparison, resolved-2025-Q4 digest-bound CSV, genuine stale SHA HTTP 409, a manual unpublished 2027-Q1 without fallback, returning to 2026-Q3, bilingual continuity and mobile keyboard focus without document overflow. The live reviewed Stats NZ April–June 2011 fixture has one suppressed Area Outside Territorial Authority observation and one numeric Ashburton District observation (12,605), with 2/2 published records but 1/2 numeric values; the CSV leaves the suppressed cell empty. The stored Phase 7 Waikato/Auckland comparison freeze SHA is checked unchanged.

The browser run used an isolated database copy and a restored verified Chrome headless runtime. This is evidence of the local tested feature, not enterprise deployment or physical Windows packaging acceptance. Screenshots and JSON check report are generated under `artifacts/phase8-comparison-*.{png,json}`.
