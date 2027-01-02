# SkillsPulse NZ: maintainer map

Use this page to choose a change boundary and the right evidence, not as a second release log. For the application itself start with [the user workflow](docs/USER-WORKFLOW.md) or the [installation-free example](docs/examples/README.md).

| If changing… | Read first | Verify for the change |
|---|---|---|
| Source data, units or a published number | [data dictionary](docs/DATA-DICTIONARY.md), [import](skillspulse/import_data.py), [SQLite model](skillspulse/db.py) | Run the public gate; for the full reviewed dataset follow [release gates](docs/QUALITY-GATES.md). Never turn an unavailable value into zero or switch releases to fill a gap. |
| A saved observation, chart or export | [saved-reference design](docs/adr/0005-explicit-decision-workspace.md), [workspace](skillspulse/workspace.py), [catalogue](skillspulse/workspace_catalog.py), [browser handoff](static/workspace.js) | [Current-view export tests](tests/test_workspace_view_export.py) cover selection and ordering. With full data and Chromium, [reopen a saved quarter](tests/browser_workspace_reopen_quarter.py) from Workspace; confirm the original period rather than the latest. |
| Desktop start, stop or distribution | [desktop entry](skillspulse/desktop.py), [portable setup and acceptance](docs/WINDOWS-PORTABLE.md) | An HTTP response or a green Windows-hosted source check does **not** prove the packaged EXE opens. Use a separate extracted candidate and disposable profile; exercise actual start, duplicate start, authenticated stop and restore before replacing a desktop installation. |
| Optional AI or enterprise deployment | [local AI](docs/LOCAL-AI.md), [deployment plan](docs/ENTERPRISE-DEPLOYMENT-PLAN.md) | Keep optional inference and experimental deployments separate from the default local data application. Do not describe unrun model or tenant tests as release evidence. |

**First check on a fresh clone:** `python -m tools.quality_gate` (Python ≥3.10 plus Node.js). The [executable checklist](tools/quality_gate.py) and [Actions workflow](.github/workflows/quality.yml) are the source of truth for its scope. Its public data check includes a real localhost lookup and report. It does not run the full snapshot, Chromium, optional model or native EXEs.

**Review handoff:** Use the [PR template](.github/pull_request_template.md) and [release-evidence instructions](docs/QUALITY-GATES.md). Record the exact commit, package digest where applicable, user workflow exercised, and the result. For unrun work record the missing evidence, next check and who is taking it; leave the previous stable version in place. Keep test profiles, generated models, personal state and machine paths out of public evidence; do not overwrite historical reports with new results.
