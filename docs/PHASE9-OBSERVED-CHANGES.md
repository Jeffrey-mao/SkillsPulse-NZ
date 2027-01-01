# Phase 9 two-quarter observed changes

## Analyst workflow

Use the same reviewed release and like-for-like indicator filters as the existing benchmark. Select two to six series, then expand **Observed changes between two quarters**. The controls use the intersection of quarters with published **observation records** for all selected series, not a claim that each record has a nonmissing value. Both dates must be selected explicitly; the first must precede the second. A one-quarter release cannot fabricate a comparison to an earlier or later period.

The existing single-quarter benchmark and workspace save operate independently. Changing the requested pair invalidates the old two-quarter view and CSV link, without losing a still-valid single-quarter result. Changing the release or series selection invalidates the previously displayed two-quarter evidence and available-date controls. This new analysis is a separate evidence export; it does not silently add a new evidence type to saved workspaces.

## Definitions and limits

The application displays each series' source values, source statuses, and exact chosen endpoints. The new arithmetic is **end observation minus start observation**, using decimal representations of the published numeric values to avoid binary-floating subtraction artefacts. The number of elapsed quarters is reported; differences are never annualised, interpolated, or extrapolated.

- Published percentages/rates: percentage-point difference, not percentage growth.
- Relative advertisement indices: index-point difference against each category's own base, not absolute demand or vacancy counts.
- Counts or earnings levels: difference in the original published measurement unit. Total earnings endpoints are individual quarterly totals, not four-quarter annual earnings.
- A missing or suppressed source value at either endpoint makes that series' difference blank, never zero. Coverage reports numeric values at each endpoint separately and valid numeric pairs. Real published zeros remain numeric.
- The selected release, statistical group, metric, unit and adjustment all match. Actual or unadjusted observations carry a seasonal warning, with a stronger note when different quarters of the year are compared.
- This is arithmetic between published source observations, not a causal inference, proof of statistical significance, forecast, annualised growth, or invitation to sum potentially overlapping categories. Consult source caveats, units and publication vintage.

The API `GET /api/compare-change` accepts exactly `release,series,start,end`, requiring two distinct chronologically ordered common published quarters. It does not infer or substitute missing dates. The new `GET /api/compare-change-csv` additionally requires the returned evidence digest; a wrong or obsolete receipt returns HTTP 409, not a quietly recomputed export. The CSV includes both exact period values/statuses, per-series difference and its unit, coverage, published release ID/date, source URL/download/file SHA, licence, attribution, source caveat, interpretation warnings in both languages, and displayed-evidence SHA. Formula-like text cells are neutralised; numbers (including negative differences) stay numeric and missing cells remain empty.

The digest denotes equality with the locally recomputed displayed comparison, not a digital signature from the publisher, live availability or independent certification. Prior single-quarter comparison response, CSV and saved workspace identity are unchanged. There is deliberately no two-quarter save-to-workspace operation yet.

## Verification

Executed in the reviewed local database environment:

```sh
python -m unittest tests.test_compare_change_phase9 tests.test_compare_evidence_phase8 -q
SKILLSPULSE_CHROMIUM=/path/to/chrome-headless-shell python -m tests.browser_compare_change_phase9
```

**15/15 API/regression tests passed** (8 Phase 9 + 7 Phase 8). The real Chromium browser journey passed **8/8 groups**, with zero page errors and no outside browser network requests. Tested examples from reviewed source records:

- Waikato reported unemployment 5.9 (2025-Q4) to 6.3 (2026-Q3), **+0.4 percentage points**, and Auckland **−0.1 percentage points** over the same pair. Regional actual estimates explicitly flag possible seasonal effects.
- Historic 2024-Q4 to 2025-Q4: construction advertisement index 182.03 to 201.23, **+19.2 index points**; manufacturing 192.12 to 197.59, **+5.47 index points**. Neither is a change in the number of available jobs.
- 2011-Q2 to 2011-Q3: Area Outside Territorial Authority source observations both suppressed and difference null; Ashburton District filled jobs 12,605 to 13,191, **+586**. Synthetic copies separately test one missing endpoint and no available numeric pairs; the source data are never changed.
- In the report snapshot with one common published quarter the two-endpoint controls remain disabled, rather than constructing an earlier endpoint.
- Actual downloaded CSV, tampered SHA producing HTTP 409 and clear retry message, independent prior snapshot/workspace save, bilingual language switch preserving both selected dates/result, keyboard focus and 390 px layout without document overflow were verified. Prior Phase 8 display receipt SHA and Phase 7 saved comparison evidence SHA are exact regression fixtures.

Artifacts: `artifacts/phase9-changes-browser.json`, `artifacts/phase9-changes-en-desktop.png`, and `artifacts/phase9-changes-zh-mobile.png`. These are local test artifacts, not a claim of live publication, physical Windows acceptance or statistical forecast capability.
