# SkillsPulse NZ

**New Zealand labour market intelligence | 新西兰劳动力市场分析**

A local-first bilingual analytics application for exploring official workforce and employment statistics, comparing published indicators and preparing traceable decision evidence. It runs on your own computer, without a paid API or a required cloud model.

## See a real result without installing

[Open the verified 2023 Census example](docs/examples/README.md): Waikato 2,286 and Auckland 17,826 employed usual residents aged 15+ in ANZSCO 2613. Includes the actual application screenshot, exact exported CSV and a read-only report. These are historical occupation counts, not vacancies or current demand.

**First time using SkillsPulse?** Follow the [first-use workflow guide](docs/USER-WORKFLOW.md) to find a published indicator, compare the right measures and export an evidence brief.

## What you can do

- **Explore the labour market:** national employment and unemployment, mean hourly earnings, filled jobs, and historical job-advertisement indices.
- **Find the right indicator:** cross-publication English/Chinese search across industries, regions, occupations and available metrics, with exact source definitions.
- **Compare published periods:** same-source benchmarking and two-quarter observed changes, including percentage points or index points where applicable. Missing or suppressed values remain unavailable.
- **2023 Census occupation profile:** compare detailed occupation counts for employed usual residents aged 15+ across official regions at the Census reference date. This is a separate point-in-time source, not current vacancies, demand or salary.
- **Occupation and regional workforce context:** review historical occupation counts alongside explicitly separate later aggregate indicators, with a source-linked printable brief and CSV.
- **Build decision evidence:** save named workspaces, follow explicitly selected local thresholds, and export source-linked CSV or printable evidence briefs.
- **Protect local work:** persistent interface preferences, combined verified backup and explicit recovery into a pristine destination, and reviewed source maintenance. No automatic overwrite.
- **Optional local AI:** source-bound evidence selection with validated numeric results and a deterministic fallback; no generated statistics or required paid model.

### Latest release — 0.23

Improves portable startup and recovery: verifies the bundled embedded Python runtime before launch, detects missing or unreadable UI/data files, refuses empty or corrupt main databases, preserves explicit safe Stop, and provides bounded, privacy-safe diagnostic codes. Rules-only use still needs no local model or paid API. [Portable setup and repair guide](docs/WINDOWS-PORTABLE.md).

## Get started

### Windows portable

Check the repository's [Releases](https://github.com/Jeffrey-mao/SkillsPulse-NZ/releases) for an available full Windows x64 portable package. If a package is provided, extract the **entire folder**, not just one executable.

| File | Purpose |
|---|---|
| `SkillsPulse.exe` | Open the local application |
| `Stop SkillsPulse.exe` | Stop only its authenticated local service |
| `SkillsPulse AI.exe` | Optional verified local CPU inference |
| `SkillsPulse Maintenance.exe` | Independent reviewed-data maintenance; stop the main app first |

For building the portable package from source, follow the [Windows build and acceptance guide](docs/WINDOWS-PORTABLE.md). No system Node.js or administrator service is required for the complete portable package. See [local AI setup](docs/LOCAL-AI.md) for optional model size, exact hashes and licence details.

### Run from source

Python 3.10+ is required. In the repository folder, reconstruct the reviewed quarterly data:

```bash
python -m skillspulse.import_data --download
```

The pinned Census reference is separate. Run the download command **only if** `data/reference/figure-nz-census-occupation-region-sex-2023.csv` is absent; it deliberately refuses to overwrite an existing file:

```bash
python -m skillspulse.census_occupation --download
```

Run the build command **only if** `data/census-occupation.sqlite3` is absent:

```bash
python -m skillspulse.census_occupation --build
```

Then verify the reference and start the local desktop entry:

```bash
python -m skillspulse.census_occupation --check
python -m skillspulse.desktop start
```

The server binds only to IPv4 localhost; the browser opens the authenticated local instance. To start without the desktop launcher, run `python -m skillspulse.server`, then visit [http://127.0.0.1:8765](http://127.0.0.1:8765). Use `Ctrl+C` to stop that console. On Windows, use `py -3` if `python` is unavailable.

## Data provenance

The reviewed quarterly snapshot remains unchanged: **seven release keys, 576 published series and 37,081 observations**, including 2,839 explicitly missing/suppressed cells. Latest included quarter: **September 2026**. Newest included publication: **8 December 2026**.

| Publisher | Coverage |
|---|---|
| Stats NZ — Business employment data | Filled jobs and related employment series |
| Stats NZ — Labour market statistics | Selected HLFS/QES employment, unemployment and mean ordinary-time hourly earnings |
| MBIE — Jobs Online quarterly report | Published annual percentage-change snapshot |
| MBIE data via Figure.NZ | Historical occupation, regional, industry and skill-level indices, ending December 2025 |
| Stats NZ 2023 Census via Figure.NZ — independent reference | 6,086 total-sex count observations, 5,795 numeric, 291 confidential; 358 occupations × 17 geographic scopes |

Every included number is tied to its exact published source, measurement, period, licence and SHA-256 provenance. The current MBIE snapshot does not pretend to include the full raw current CSV or recreate missing historical data. The Census reference counts employed census usual residents aged 15+ as at 7 March 2023; moderate quality, imputation and random rounding, not a current job market count. See [Census reference and licence](docs/PHASE13-CENSUS-OCCUPATION.md), the [data dictionary and attribution](docs/DATA-DICTIONARY.md), [glossary](GLOSSARY.md) and [reviewed data maintenance guide](docs/PHASE8-MAINTENANCE.md).

This is an independent analytical project, not endorsed by Stats NZ or MBIE. Filled jobs and advertisement indices are not vacancy counts; aggregate earnings are not individual or occupational salary estimates. Comparisons are descriptive, not causal forecasts. The application is not a live feed, public hosted service or production enterprise identity deployment.

## Privacy & technical resources

Private preferences, decision workspaces, watches, local backups and optional model files stay on the user's own machine and are excluded from the public repository and distribution. Normal statistical analysis is read-only against the reviewed database; explicit local state and recovery operations are separate. Public source visibility does not grant an additional software licence or production deployment rights. Public data and third-party assets retain their separately stated licences and attribution.

- [Indicator discovery](docs/PHASE10-INDICATOR-DISCOVERY.md)
- [Combined backup & recovery](docs/PHASE10-COMBINED-RECOVERY.md)
- [Local threshold watch workflow](docs/PHASE9-WATCH.md)
- [Latest verification and technical limitations](docs/PHASE23-VERIFICATION.md)

Historical engineering records and version tags are preserved in Git. The application is tested in isolated local profiles; enterprise customer identity, infrastructure and production deployment require separate controlled validation.

### Verification from source

```bash
python -m unittest discover -s tests -v
python -m skillspulse.refresh check --deep
```

Optional browser verification uses installed Playwright/Chromium. See the latest verification report for reproducible test details. The synthetic tenant identity/backup experiments require separate dependencies documented in their technical test files and are **not** part of the portable desktop runtime.

For maintainers, the [engineering quality and release gates](docs/QUALITY-GATES.md) explain the reusable public-source checks, the separate full Windows acceptance and commit/package-bound evidence.
