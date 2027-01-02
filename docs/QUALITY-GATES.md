# Engineering quality and release gates

These gates keep changes independently reviewable without turning SkillsPulse into a continuous feature churn project. They **do not** change business data or certify an enterprise deployment.

## Public source: every PR and main push

On a clean Git checkout with Python 3.10+ and Node.js for development:

    python -m tools.quality_gate

The same command runs in GitHub Actions on Linux/Python 3.10 and Windows/Python 3.14, with fixed upstream action commit IDs. Python minor-series updates deliberately pick supported patch versions; the gate prints the actual Python, Node and SQLite versions. No API key, account, Python package install, official Stats NZ download, local model, existing database or personal workspace is required. It checks Python/JS syntax and Git whitespace (not a full style lint); builds a temporary SQLite database from the five tracked reviewed data sources, fully reconciles their 2,163 observations, and tests exact bilingual/quarter retrieval, missing-data behavior, provenance and local HTTP/report delivery. Additional synthetic fixtures verify data revisions and suppressed observations.

This is not the full-data or native-device test suite. It checks only the public portable source. No claim of passing hosted CI can be made until an actual Actions run for that commit succeeds. After review, configure these jobs as required checks if repository settings and plan support it. This patch does not change settings.

## Full release gate (maintainer, isolated disposable candidate)

Use a fresh clone with core.autocrlf=false; never run a rebuild, tests or acceptance in a live installed user profile. Set SKILLSPULSE_STATE_DIR to a fresh separate directory. Obtain or verify only the pinned artifacts following the existing setup instructions. Run:

    python -m skillspulse.refresh check --deep
    python -m skillspulse.census_occupation --check

If data, browser or runtime changes, rerun the relevant unit/real-browser tests on the full data and capture exact result counts. See the portable guide for supported test entry points. A full data snapshot must not substitute unsupported quarters, suppressed values or differently defined indicators. Use an actual separate Windows extraction, confirm start twice, one service only, known published value, save evidence/export/restore, safe Stop and rollback. Optional model checks are separate. Never switch desktop shortcut or distribute until all relevant gates are independently approved.

## Immutable candidate evidence

Commit the candidate; verify status is clean. Keep outputs outside the source tree. Explicitly disable Git line-ending conversion during source-archive creation so Windows and Linux compare original committed bytes, not a converted checkout. To bind a source-only ZIP to an exact clean commit:

    python -m tools.quality_gate --receipt ../public-quality.json
    git -c core.autocrlf=false -c core.eol=lf archive --format=zip --output=../candidate-source.zip HEAD
    python -m tools.release_evidence --kind source --package ../candidate-source.zip --gate-receipt ../public-quality.json --output ../source-evidence.json

For a portable ZIP, use the same command with kind portable. It requires exact app/docs/launcher source bytes from the committed tree, the complete manifest, compiled status, reviewed data files and the independently pinned runtime file catalogue. A staging ZIP must be marked uncompiled; after building the native launchers the complete final manifest must include their byte sizes/hashes and set launcher_compiled to true. The checker refuses source/manifest mismatch and unexpected files. It records the whole package SHA-256 and each SQLite/raw data file identity. It neither compiles the launchers nor asserts their runtime behavior or independently reconciles data. Keep full data reconciliation, Windows actual-device output and reviewer approval separately against that same package hash before release. Record untested lanes explicitly, do not mark them passed.

The receipts are local reproducible engineering records, not cryptographic attestations of test execution. Run the command yourself or inspect the actual CI log; the JSON is not proof by itself. Do not upload private logs or personal state. Only publish when explicitly approved.
