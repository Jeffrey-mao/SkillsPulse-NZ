# Phase 11: analyst catalogue and comparable-selection workbench

## Baseline observation

In an isolated real Chromium session of accepted Phase 10 commit `868bf588`, searching **jobs** returned **336** catalogue matches, eight cards visible at once, no facet controls. Selecting Territorial authority → Filled jobs → Actual rendered **68** unsearchable comparison checkboxes. No customer data was used.

## Discovery workflow

- Browse the complete verified local **576-entry** catalogue without entering a keyword, or search by metric, industry, region, series ID and bilingual navigation synonyms.
- Refine results with independent breakdown, measurement, adjustment and publication facets. Count labels show the number remaining under other active facets; incompatible options are disabled. Clear facets resets only these refinements. Clear search closes the catalogue; Reset filters restores the selected publication default.
- Sort by relevance, newest observation period, oldest observation period or indicator name. Sorting uses observation coverage, not a claim that a source is live or newest merely because it was published recently.
- Every result retains the original official publication title, source unit, adjustment, observation coverage, publication date and category labels. Opening one chooses its exact analysis controls, never combines publications or statistical classifications.
- Source catalogue requests remain local and are deduplicated; partial failures remain explicit. Corrected a cached-source transition issue where a redundant filter rebuild could cancel a pending discovery timer and leave a loading state.

## Comparable selection

The UI now mirrors the server's compatibility signature (same publication, metric, group, unit, adjustment, geography basis and survey). The exact release and measurement definition are shown before selection. If a group ever contains different signatures, a definition selector restricts candidates to one; they cannot be mixed in a single comparison.

Search within the compatible candidates without discarding checked indicators. A separate shortlist shows every selected indicator, including selections outside the current search; removing a shortlist item invalidates the stale comparison. Clear search only unhides candidates; Clear selection explicitly clears checked indicators. The existing 2–6 series bound, same-quarter calculations, observed changes, source digest, CSV and local workspace evidence semantics remain unchanged.

## Actual browser evidence

`tests/browser_analyst_workbench_phase11.py` exercises keyboard catalogue browse, Chinese manufacturing earnings query, regional jobs count reduction (336 → 16), conditional facets, period/name ordering, selection of Hamilton and Tauranga among 68 jurisdictions with a hidden checked scope, actual 2026-Q3 filled jobs values 74,814 and 62,773, selection preservation when searching or changing language, explicit removal/invalidation, six-item limit and 390px keyboard/mobile use. No browser runtime errors or external requests.

Artifacts: `phase11-discovery-baseline.json`, `phase11-discovery-before.png`, `phase11-comparison-before.png`, `phase11-discovery-after.png`, `phase11-comparison-after.png`, `phase11-discovery-mobile.png`, `phase11-comparison-mobile.png`, and `phase11-discovery-browser.json`. All use disposable local state. No live feed, source mixing, real customer data or physical Windows acceptance is implied.
