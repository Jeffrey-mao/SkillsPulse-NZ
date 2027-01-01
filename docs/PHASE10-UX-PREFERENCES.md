# Phase 10 — Analyst UX feedback, local preferences and saved evidence

## Direct feedback addressed

A user of the Windows application reported that the saved baseline selector was blank and that the metric/industry search and broad dashboard looked amateur. No live personal user state was accessed for this correction.

The exact accepted Phase 9 commit `8e4a723f8faa44c5c806788ef0c31f3414e05d5f` was reproduced in real Chrome with disposable state. The saved baseline select really had **zero options** when the selected workspace had no evidence or only a persisted, valid comparison. A persisted single numeric observation gave one option. Those are verified reproduction cases, not proof of what was in the actual user's workspace. The prior search similarly returned zero for unemployment or Chinese manufacturing while narrowed to an unrelated release/metric despite valid official sources elsewhere.

Phase 10 makes selection state explicit: loading, unavailable, legacy awaiting migration, empty selected workspace, comparison-only saved evidence, unverified/missing evidence, or a verified numeric observation. No blank select: a meaningful placeholder and reason appear alongside direct controls to refresh, ask/save a single numeric observation or switch workspace. The selected evidence card shows exact value, quarter, adjustment, original publication and official/licence links; the user can navigate by keyboard directly to the saved record. The current selected workspace is named, so users can switch if their evidence lives elsewhere. A threshold watch still requires exactly one valid numeric observation and does not convert comparisons into artificial single-level evidence.

The dashboard shell uses compact professional typography, consistent KPI-first layout, source vintage always visible, exact selected release title, keyboard-visible sticky section navigation, mobile responsive grouping and an optional quick-start explaining the analyst's actual path from questions to evidence, comparisons and backups. The indicator discovery is documented separately. No invented statistics, expanded source licences, live feeds, or production readiness are claimed.

## Persistent preferences

A stable local `preferences-v1.json` (same local state directory across releases and listener ports) stores only language (English/Chinese), whether the quick-start is hidden, schema version and optimistic revision. First read does not write to disk. Explicit changes require the local session header and atomic writer lock. A stale window re-reads the current setting instead of overwriting; corruption is preserved, and current in-browser language remains available even if local persistence fails. No questions, analytics history, workspace names, identifiers, recordings or model data are included. Older app versions ignore the new file; locally saved workspace/watch formats are unchanged.

The language selection and guide state were verified after an actual desktop restart on a different port, with exact workspace/watch/preference SHA unchanged. Keyboard navigation, mobile 390px and the system reduced-motion preference were exercised in the actual browser. Automated accessibility checks are useful regression evidence, not a replacement for manual assistive-technology and colour-contrast validation.

The public repository contains code and attributed public aggregate-source metadata only; all user-private preferences, workspaces, threshold rules, recovery journals, backups and model files are excluded from the shareable runtime package/Git.
