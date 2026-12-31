# SkillsPulse NZ | 新西兰就业数据分析 · Phase 2

A local-first, bilingual labour market explorer with controlled statistical questions and evidence reports built from **actual published aggregate data**, with traceable source, licence, revision, and measurement units. Independent prototype, not affiliated with Stats NZ or MBIE.

## Run | 使用

Python 3.10+ is required (no Node, hosted API or paid dependency). Unzip the project and run in its folder:

```bash
python -m skillspulse.import_data
python -m skillspulse.server
```

Open **http://127.0.0.1:8765**. The server is intentionally local-only, read-only, and does not upload data. Change port with `--port 8766`. `Ctrl+C` stops it. On Windows, if `python` is not found use `py -3`. The package includes reviewed raw source artifacts and a ready-to-use derived database. Importing again is safe/idempotent. For source code alone, the Stats download can be fetched using `python -m skillspulse.import_data --download`; a new/unexpected file must pass separate review rather than being silently accepted. The full MBIE raw CSV remains inaccessible and is not pretended to be present.

## What's included
- Stats NZ business employment release September 2026: 462 published series, 26,833 observations, 62 quarters, with 2,839 suppression cells explicitly null.
- MBIE report snapshot 2026 Q3: 28 national, regional, industry and occupational **annual percentage changes**, no invented index levels or history.
- Two independently verified Figure.NZ historical MBIE CSVs, ending December 2025: eight occupation and ten regional series; 1,098 values, full 61 quarters per series, base Dec 2010=100.
- Phase 2 adds 51 official Stats NZ HLFS/QES labour market series and 8,085 actual observations; national/region employment and unemployment rates, national/sector/industry average ordinary-time hourly earnings (gross mean). Total **559 series and 36,044 records across five independent release keys**. These values are statistical data observations, **not vacancies or 27,959 jobs**.
- English/Chinese deterministic natural query and downloadable evidence report (no AI or arbitrary SQL; queries unsupported metrics refuse), supported dimension/metric/adjustment filters, keyword search, historical charts, source trace, exact CSV export, responsive narrow screen. Publisher category names and attribution text remain original English. Comparison shows year-over-year level change; total earnings uses matching four actual quarters. Report snapshot displays no inferred history.

## Test
```bash
python -m unittest discover -s tests -v
# optional browser tests require Playwright and an installed Chromium:
python -m pip install playwright
python -m playwright install chromium
python -m tests.browser_e2e
python -m tests.browser_phase2
```
Set `SKILLSPULSE_CHROMIUM` to an existing Chrome/Chromium executable if desired. Tested actual browser in Dot cloud, not Windows/macOS installation or a phone. No auth, multi-user hosting, automated refresh, forecast, individual/occupation salary, median hourly pay dataset, detailed occupation CSV, or LLM/AI inference in Phase 2. No public repo/release.

## Source licences and engineering notes
Original/derived public data credits, exact hashes, source scope and permissions are detailed in [DATA-DICTIONARY](docs/DATA-DICTIONARY.md), [glossary](GLOSSARY.md), [ADR](docs/adr/0001-statistical-series-before-ai.md) and [tools workflow](docs/TOOLS-AND-PHASE1.md). Code remains a local private working project; data source licences apply to data, not automatically to the software. The official government marks/graphics are not used.

Phase 1 is preserved separately. See [Phase 2 rollback](docs/PHASE2-ROLLBACK.md) and [supported interactive queries](docs/PHASE2-QUERY.md). The source archive contains public aggregate data; do not re-upload private data.
