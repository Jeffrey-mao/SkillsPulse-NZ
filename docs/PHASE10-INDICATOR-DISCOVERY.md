# Official indicator discovery (Phase 10)

## Why the workflow changed

The Phase 9 search operated only after the publication, breakdown, metric and adjustment filters. A locally reproduced browser session showed that searching **Unemployment rate** from the default business-employment source and searching **制造业** (manufacturing) both yielded zero results, despite relevant official published series. The existing series search did not identify another source or provide an obvious safe next step.

Phase 10 separates two jobs:

- **Search official indicators** searches the complete locally verified catalogue across releases by default, or only the currently selected release when the user chooses that scope. Terms may include metric, region, industry, adjustment, source title or series ID. Multiple words must match; common Chinese and English navigation aliases support terms such as 制造业 时薪 (manufacturing hourly earnings) and 建筑 招聘广告 (construction advertisements). Navigation aliases are not equivalences between official classifications.
- **Current selection** still uses the exact native publication, breakdown, metric, adjustment and series controls. A discovery result lists the original label/publication, coverage and unit and provides a keyboard-accessible Open indicator button. Opening a result chooses the exact release and compatible filters; it does not combine releases or change the statistical meaning. The current selected series is explicitly summarized. Clear search keeps the analysis scope; Reset filters restores the selected publication's default scope.

Search results are bounded to eight visible rows initially, with Show more. Catalogue downloads are deduplicated in memory and read only from local verified publication APIs. If a source catalogue fails to load, the result explicitly indicates incomplete coverage and presents Retry search. An empty selected-release search is distinguishable from an empty all-release search. Selecting a new indicator clears prior chart values and disables CSV until the selected data loads; a failed trend load presents Data unavailable and an explicit Retry indicator control.

Comparisons remain same-release, same-definition and same-adjustment. The search cannot merge MBIE historical advertisement index levels with the later annual-change report snapshot, or infer filled jobs from advertisement indices. Chinese navigation labels retain original publisher labels alongside translations where applicable. No new source publication, live feed, forecast or private user state is introduced by this workflow.

## Actual browser validation

The local Chrome flow in `tests/browser_explore_phase10.py` uses the verified official snapshot and disposable state. It checks:

- cross-release unemployment search selects the national seasonally adjusted Stats NZ observation (5.7);
- bilingual manufacturing hourly-earnings search opens the published industry metric by keyboard;
- Chinese construction recruitment search opens the exact historical MBIE index (201.23), preserving the same-release manufacturing comparison (197.59);
- scoped empty state, all-source recovery, clear and reset;
- injected trend 503 clears stale data/export and retry restores 197.59;
- injected catalogue 503 marks incomplete results and retry recovers;
- Chinese 390px responsive/mobile and keyboard controls;
- no runtime JS error or unsolicited external request.

Actual evidence: `artifacts/phase10-explore-browser.json`, `phase10-explore-before.png` (prior isolated Phase 9 browser), `phase10-explore-after.png`, `phase10-explore-mobile.png`. Tests do not alter live customer or personal state. This is local Chromium validation, not independent physical Windows acceptance.
