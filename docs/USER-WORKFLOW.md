# From a question to a traceable decision brief

SkillsPulse NZ runs on your computer. No model, account or paid service is required for its reviewed statistical queries. The local application shows the evidence scope and publication/observation dates; it does not infer current vacant jobs, individual salaries or occupational demand from aggregate sources.

## Choose the right route

| If your question is about… | Go to | What to do next |
|---|---|---|
| A specific published rate, count or mean | **Ask** | Ask one metric and period, review the exact source, save the observation or download its evidence report. |
| Which published indicator supports your decision | **Guided analysis** or **Explore** | Choose the intended task, region/industry and exact indicator. Check the original source, unit and adjustment. If there is no match, consult Data trust rather than guessing. |
| Comparing equivalent regions or industries | **Compare** | Pick 2–6 matching series in the same published release/quarter and compatible measurement. Inspect evidence receipts; download CSV. |
| The historical local occupation workforce | **Occupation profile** | Select original ANZSCO four-digit group and Census region. The Overview example opens an exact Waikato/Auckland 2023 comparison. Broader later indicators are separate evidence, not a join. |
| A decision memo or briefing | **Workspace** | Save reviewed Ask and comparable quarterly observations. Name a workspace if useful, then export the printable brief or CSV. |
| Following a published change | **Watch** | Pin a saved observation and a threshold. Evaluate only comparable reviewed published observations; not a live alert feed. |
| Recovering your saved work | **Backup** | Export combined backup. Explicitly restore only into an eligible destination; never silently overwrite. |
| Publication date, missing cells or source integrity | **Data trust** | Read coverage gaps, source dates, integrity, and separate status checks. Use independent Maintenance for reviewed activation or rollback only. |

## A complete first-use example

1. From **Overview**, choose **View evidence** on unemployment. This opens the reviewed national source: 5.7% for the 2026-Q3 seasonally adjusted series in the included reviewed data. Actual (not seasonally adjusted) regional rates are a different measurement.
2. In **Ask**, change the question to "Waikato unemployment rate", then **Find answer**. Until reviewed, the previous measure is cleared. The included actual Waikato result is 6.3% at 2026-Q3, with the source and original adjustment.
3. Open **Exact source details and limitations** to inspect the source, units and series ID. Click **Save observation to workspace** and follow the saved-evidence link.
4. In **Workspace**, inspect the saved source/date, original series, unit and adjustment. For a verified single observation, choose **Open saved quarter in Explore** to reopen its original release, series and selected quarter after rechecking the saved reference. The chart uses up to 12 source records ending at that saved quarter, with that exact observation selected; the separately labelled latest-full-series headline still represents the actual latest published record. The action replaces only the temporary Explore selection. Unverified or changed references cannot be reopened and no latest value is substituted. Then choose **Printable brief** or **Download whole workspace CSV** when you need a handoff. The summary separates verified, missing and unresolved source cells. All selected original series and source locators remain in the CSV, including suppressed or unresolved references without numbers.
5. The local search, verification filter and sort act on your view only. For a focused handoff, choose **Download current view CSV**: it contains exactly the visible references in display order at the time of the click, including explicit coverage/status and no values for unverified cells. The CSV identifies the selected item count and full workspace item count. If the workspace revision changes, reload and retry; it never falls back to all references. **Download whole workspace CSV**, other reports and backups still contain the complete selected workspace in original saved order. Share an offline report for read-only review, or the verified JSON backup for an independent colleague to merge in a local Workspace with the same published sources. An unresolved backup is refused, not silently replaced. Workspace names are local; share only with intended recipients.

If a request fails, the relevant loading/error message and retry control remain visible. Previous unverified figures and export controls are not left attached to a changed question or unsuccessful result. A temporary failure is not evidence of absent data. An unsupported question, suppressed cell, missing scope and network failure are different situations; never substitute one for another or interpret missing as zero.

The [demonstration result](examples/README.md) contains a public-only actual screenshot, exact CSV and offline sample report for the historical occupation workflow.

### Returning to threshold watches

Open **Watch** and review saved rules and the current-session local review time separately from each point’s quarter and official publication date. Existing rules apply across all your local workspaces; the current workspace controls only the baseline picker. Review latest approved snapshot reads the installed data, not publishers. If a review fails, old numerical results are withheld until retry; use **Data trust** to review planned releases and explicit update procedures. Changing a baseline clears the previously entered threshold, so review the new unit and re-enter the intended level. An unchanged or missing later quarter is not a newly arrived alert.

### Reviewing data status and explicit maintenance

Data Trust distinguishes the actual included official publication and coverage from the planned future publisher calendar. A status read or publisher metadata failure is not evidence of data corruption, absence or an updated release. Read-only metadata checks never activate new statistics. In the independent local maintenance console, stop the target application, select the exact candidate or known-good backup and inspect the full review; changing selection or refreshing status clears the previous approval. An unconfirmed operation must be reconciled before trying again. Existing workspaces and backup snapshots remain separate.

### Optional AI evidence focus

Choose **Find answer** for a deterministic official lookup or **AI evidence focus** to optionally select one existing verified observation/comparison. Exact source details, save and report are available while the model is working; the initial report contains only exact statistical evidence. A validated choice can enrich a later report with a session-verified focus. The model receives verified aggregate evidence, not the original question, and does not generate numerical facts. Unsupported or missing observations never request inference. A failed model request requires the same exact evidence to be reverified before keeping it visible; stale or changed data requires another lookup. Original source precision and publication dates are distinct from the rounded headline and observation quarter. Four-quarter sums compare explicitly stated ending quarters in the same original measurement unit.


### Reading trend charts and comparisons

The headline shows the full reviewed series, not the selected chart window. Choose a custom quarter range, then inspect an individual quarter or the exact table. The scale note distinguishes zoomed axes (zero excluded), zero-inclusive axes and unavailable numeric scales; zoom helps inspect small changes, not exaggerate economic significance. A single published period uses a zero-based bar instead of a trend line. Gaps remain unconnected; missing or suppressed values are not zero. Exact source decimals, status and raw cells are retained in selected-window CSV and printable HTML, with original source and licence. Comparisons show bars only when the selected common period has at least two numeric values. If an export is stale or unavailable, explicitly rerun the comparison before saving or exporting; an earlier completed save applies only to its original selection.


### Discovering the right measurement and source

Search for a metric, original scope, published series ID or source. English and Chinese known terms work together, including e.g. 怀卡托就业率. Use explicit terms such as employment rate (working-age population), unemployment rate (labour force), HLFS (household survey), QES (business survey), employee location or workplace location. Exact original labels remain visible, with navigation aliases for known scopes. A query such as Construction advertisement 2026 Q3 finds the reviewed catalogue whose coverage contains that quarter; it does not promise a numeric observation or make that quarter the latest. Choose the exact indicator and then the desired published quarter. Historical advertisement index levels and single-quarter annual percentage changes are separate measures. Local scope filtering matches scope names, not the shared metric or publication name. Missing salary and vacancy measures are not substituted; suggested typo recovery requires an explicit search click. The selected chart and source CSV remain unchanged until a result is opened. Expand Measurement definitions to review key denominators, units, geography and classification boundaries.
