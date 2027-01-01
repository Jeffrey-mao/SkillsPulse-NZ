# Phase 13 — Historical Census occupation context (separate reference)

## Verified data and redistribution

- Stats NZ 2023 Census detailed occupation by region of usual residence and sex, via Figure.NZ: https://figure.nz/table/93JjK3JipxibN5z0
- Public CSV download: https://figure.nz/table/93JjK3JipxibN5z0/download
- Dataset publisher attribution: Stats NZ originally prepared the underlying data for the Ministry of Ethnic Communities; Figure.NZ restructured it. The table's HTML/JSON-LD explicitly declares Creative Commons Attribution 4.0 International: https://creativecommons.org/licenses/by/4.0/
- Source metadata: https://datainfoplus.stats.govt.nz/item/nz.govt.stats/7c1335e0-c2c7-4217-ac48-bfc7a68aea48
- Reference date: 7 March 2023 Census Day. Figure.NZ dataset metadata does not provide a verified specific publication date, which remains null. This is not the retrieval date or latest quarterly source.
- Source CSV downloaded over the official public Figure.NZ link with HTTP 200, text/csv; exact size 7,026,737 bytes; SHA-256 `d502ab394f2e3677adc969f9a71a7684aee5cddab7c0ba23ae23f8243e8388e5`. No sign-in, scraping individual records, or bypass.
- The complete raw source is an aggregate public statistical table with no individual identities. Raw CSV and derived reference DB are kept separately from the normal quarterly import and may be bundled under its attribution. No user data is involved.

## Bounded profile

The raw data has 38,880 uniquely keyed rows (18 geography codes × 360 occupation categories × 3 sex categories × 2 units). The profile deliberately selects **original Count rows with source sex Total**, four-digit ANZSCO occupation codes, the 16 official regional council areas plus the exact published Total New Zealand row. It excludes the source Area Outside Region (label Chatham Islands, not a standard regional council scope), two total occupation codes, male/female subdivisions and derived per-1,000 rates. It never infers totals, exposes implied confidential counts from rates or sums source-rounded values.

There are 6,086 exact selected rows (17 geography codes × 358 occupation codes), of which 5,795 contain published integers and 291 are explicitly confidential, stored null with empty raw source cell. There are no literal published zeros in this selected subset. Exemplar exact rows: Waikato, software and applications programmers (2613) 2,286; registered nurses (2544) 4,575; national 2613 count 38,946. These are **employed census usually resident persons aged 15+ as at the 2023 Census**, not current labour demand, job openings, vacancies, qualifications, workplace location, individual salaries or year-over-year trends.

The source advises moderate data quality; 83.7% form response for occupation, 16.3% imputed; random confidentiality rounding. Regional and national scopes overlap, categories/totals should not be added and suppressed values cannot be inferred. Do not treat occupational labels as direct skill requirements or detailed comparability across census years.

## Reproducible explicit operator workflow (no startup downloads)

From the project root, using the supported Python runtime (verified with Python 3.12):

```
python -m skillspulse.census_occupation --download
python -m skillspulse.census_occupation --build
python -m skillspulse.census_occupation --check
```

The first two commands only create absent targets (existing files are refused/preserved); the third is read-only deep reconciliation of the exact raw source and compiled profile. Explicit `--raw PATH --db PATH` overrides permit an independent staging directory. A redirected URL, changed source hash, or unexpected content type is rejected, not silently activated. The normal application never performs these commands automatically. No quarterly data schema, existing source receipts, workspace records or model sources are changed.

Files: `data/reference/figure-nz-census-occupation-region-sex-2023.csv`, `data/census-occupation.sqlite3`. Pinned logical ordered row SHA-256 `f68cbfaab0a694835ab4e00a5d83f87b61ea2834277e9cbd290d44d18c24c5e3` is independent of SQLite's physical encoding. The compiled cloud SQLite artifact SHA-256 is `53e5275383f6a1c88c86243b4b4a13ae81e9fb14fd7ba938ef0923a21f1e7fce` (physical bytes may differ on rebuild across SQLite versions).

Every local read verifies strict SQLite schema, quick check, canonical pinned metadata, approved dimensions/coverage and independently pinned full logical row digest. A separate app server snapshot wrapper can freeze file epoch and reject source changes mid-run. Reconciliation compares every stored selected record to independently parsed pinned raw bytes.

## Query contract

`snapshot_info(db)`, `catalog(db)`, `profile(db,region_code,occupation_code)`, `compare(db,mode,fixed,selected)`, `reconcile(db,raw)`. Exact region and occupation codes; 2–6 unique selections for comparison, either fixed occupation with regions or fixed region with occupations. National/region overlap warnings; no sum, rank of labour demand, trend, or forecast. Both results include source metadata, explicit historical reference date, known selected coverage and recomputed evidence digest. The receipt detects change, not a signed publication attestation.

Tests cover every selected source row/label/value/status, metadata and raw SHA tampering, injected/malformed IDs, coverage, exact examples, confidential missing values, safe no-overwrite full explicit build, and mocked strict download validation. Actual public bytes were obtained and separately SHA-checked before import.

Independent source cross-check: the public original workbook downloaded from the linked Figure.NZ source-dataset endpoint was 1,139,946 bytes, SHA-256 `5aa8a79b364afca638020d8ed9af1e30d4beace77a5985ae8588b3b7ffe51540`. For the 17 allowed geographies and 358 four-digit occupation codes, all 36,516 workbook records across source sex categories and value units matched the corresponding Figure.NZ CSV values/status (34,552 numeric, 1,964 confidential), after mapping the workbook national label `Total` to the published CSV label `Total New Zealand`. This is independent review evidence only; the source workbook is not bundled.
