# Workforce evidence: occupation and regional context

The reviewed occupation profile answers a historical count question. A later regional labour-market survey or paid-job statistic answers a different question. The new guided context brief intentionally puts these independent observations into two separate evidence blocks and never joins, subtracts, divides, averages, forecasts or ranks them.

## What the application reads

- Historical: the separately pinned 2023 Census reference (7 March 2023, employed usual residents aged 15+, total sex, four-digit original ANZSCO occupation group, usual-residence geography).
- Later: the latest observation in each individually reviewed active source, same explicitly selected region if an unambiguous matching geographic category exists. HLFS unemployment and employment use actual rates, all occupations. BED uses actual employee-location paid filled jobs; for New Zealand total it selects the original Total Industry actual series, not a regional sum. MBIE uses its published unadjusted annual advertisement index change, not advertisement count or occupation-specific demand.
- Selected peers get the same independent measures; national and regional scopes overlap. The application does not combine them.
- A missing reviewed source, ambiguous/nonexistent exact geography, missing latest observation, or confidential Census count is visible as unavailable. No pooled region, seasonally adjusted series, earlier quarter or inferred cell is substituted. Manawatu-Wanganui/Manawatu - Whanganui are explicit reviewed label spelling equivalents only.

Current example from the **same unchanged** reviewed sources:

| Independent measure | Scope | Period | Published value |
|---|---|---|---:|
| Census 2613 software and applications programmers | Waikato Region, usual residence | 2023-03-07 | 2,286 people |
| Same Census group | New Zealand total | 2023-03-07 | 38,946 people |
| HLFS unemployment, actual | Waikato | 2026-Q3 | 6.3% |
| HLFS employment, actual | Waikato | 2026-Q3 | 63.8% |
| BED paid jobs, actual, employee location | Waikato | 2026-Q3 | 220,519 jobs |
| MBIE annual job-ad index change, unadjusted | Waikato | 2026-Q3 | +5.0% |

None of these later indicators is a current count of occupation 2613 or evidence of an occupation-specific shortage. Actual national rates differ from the separately labelled seasonally adjusted headline metrics. For example, the current reviewed Nelson geography has no separate matching HLFS or MBIE regional scope; the grouped South Island regional categories cannot substitute for it.

## Evidence and export

The new endpoint recomputes the exact data with immutable snapshot guards. Each independent later row includes source release, exact series/observation where available, status, unit, adjustment, source locator where supplied, geographic basis, publisher, publication time, licence, attribution, source SHA and observation digest. An export must match the whole displayed result SHA; stale or changed evidence is refused with 409 or 503. CSV uses distinct block tags and blanks for unavailable measurements; HTML provides printable bilingual interpretation and readable source URLs. Neither export adds unsupported figures. No user workspace, watches, preferences or database is changed by this read-only workflow.

Only the same previously reviewed quarterly and Census source files are shipped. The separate Census dataset licence and original selection remain documented in [the Census reference](PHASE13-CENSUS-OCCUPATION.md); [the data dictionary](DATA-DICTIONARY.md) covers the quarterly sources. The feature is descriptive support for an analyst, not a vacancy, job-demand, shortage, salary or production enterprise decision system.
