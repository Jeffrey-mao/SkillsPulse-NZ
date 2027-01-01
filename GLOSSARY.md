# SkillsPulse NZ — glossary and domain constraints

- **Published release**: a named official quarterly release; source artifact has download URL, retrieval date and SHA-256. A later release may revise past observations; each original artifact remains identifiable.
- **Series**: official indicator with fixed unit, adjustment and dimensions. Series may be selected independently, not joined merely because dates match.
- **Observation**: one series/period, either numeric or missing with explicit source status. No interpolation or replacement with zero.
- **MBIE online advertisement index (AVI)**: relative change across online ads after agency deduplication. Not a vacancy count, not exact demand, not total employment, and not the number of people hired.
- **Stats NZ filled jobs**: paid employment jobs, not unique workers, job vacancies or individual salary.
- **Gross earnings**: aggregate earnings, only year-over-year comparisons are appropriate for headline interpretation; no estimated occupational salaries.
- **Geography**: publisher-provided geography. Names and boundaries vary by source; no hidden crosswalk or direct join.
- **Dimension group**: only official available breakdowns; unsupported region×occupation/industry cross-filter must not invent data.
- **Current scope**: read-only, local-first, no personal data, forecast or AI claims, no public deployment. Reversible choices are intentionally small: Python standard library + SQLite, bilingual static UI, actual published aggregate datasets, no paid dependencies.
- **Historical mirror vintage**: Figure.NZ redistribution of MBIE December 2025 series. Base Dec 2010 = 100 and published Jan 30 2026; no observations after 2025Q4.
- **Report snapshot**: transcribed one-quarter published annual percentage change from indexed MBIE report labels, not the original source CSV, index levels or a chart history. The extracted file's hash is different in kind from a publisher file hash.
- **HLFS unemployment rate**: number unemployed as a proportion of the labour force, not a percentage of all residents.
- **HLFS employment rate**: employed working-age population divided by the working-age population; not a filled-jobs count.
- **QES average ordinary-time hourly earnings**: gross mean (not median) for covered jobs/businesses and ordinary hours; not individual job offer, occupational salary, or guaranteed wage.
- **Controlled statistical question**: one recognised metric, one supported published dimension, an optional adjustment/quarter; produce evidence or reject unsupported wording.

- **2023 Census occupation profile:** a separate, single-date employed usually-resident population count (ages 15+, 7 March 2023). Original four-digit ANZSCO groups, region of usual residence, published total sex; not current job demand or vacancy, occupational wage, trend or inferred skill requirements. Source values randomly rounded; confidential counts stay missing.
