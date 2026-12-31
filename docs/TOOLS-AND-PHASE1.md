# Phase 1 design and engineering workflow

## Scope and sequence
1. Separate cloud workspace, local git only, official source/licence audit.
2. Verify data artifacts, exact units, dimensions, dates, source hashes, and independent known published values; refuse unknown schema or duplicate observations.
3. Define release/series/observation seam, persist revisions in SQLite; no unsupported joins. Use reversible defaults approved by the product brief. Build first data path, then add snapshot and historical mirror as separate release adapters.
4. Build loopback-only read API, bilingual UI, actual download, source display, narrow viewport. Source labels remain in publisher English to avoid fabricating translations.
5. Execute data/unit/API and Chromium browser checks, inspect screenshots, document limits, local commit and private Library package. No public deploy, paid service, personal data or SpeakUp change.

## Skill usage record (no cloud-global installation)
- Matt Pocock skills suite upstream `mattpocock/skills` commit `558baad362af1352fb24c7998d758ba15ed8d581`: [grill-me](https://github.com/mattpocock/skills/blob/558baad362af1352fb24c7998d758ba15ed8d581/skills/productivity/grill-me/SKILL.md), grilling, grill-with-docs, domain-modeling, tdd. Those upstream files were read as guidance; the user's separate local suite was installed by the parent in Codex, not by the cloud project. No cloud-global skill execution or installer. Applied domain vocabulary, decision tree and pre-agreed public seams to this phase. The project did not conduct an interactive full grill session: the product brief settled scope and reversible defaults, and only unresolved higher-impact choices are deferred. See GLOSSARY and ADR. Facts delegated independently; no unnecessary questions. Test protocol uses actual known-good publisher values, public API and UI. Initial implementation and tests were written as a compact first slice; not every initial test demonstrably failed before implementation, so do not claim strict universal red-before-green.
- Superpowers `obra/superpowers` fixed HEAD `522986dabe61efd8bee711a6ffe30df679cf6195`: writing-plans, test-driven-development, verification-before-completion documentation fetched and reviewed. Applied phase checklist, data seam tests, incremental verification and explicit evidence before success. No cloud plugin install or execution; no claim of strict TDD compliance.
- ECC `affaan-m/everything-claude-code` fixed HEAD `e9d7b7fea1f123b175ae11730b3ddb9af27930d9`: api-design, tdd-workflow, e2e-testing, security-review docs fetched and reviewed. Applied strict structured params, bound SQL, read-only server, error/status contracts, actual Chromium and fixture-labelled records. No coverage percentage claimed because instrumentation was not run. No global install.
- Existing Python stdlib (SQLite, HTTP, csv, ZIP, SHA), Playwright and previously verified Cloud Chrome headless shell; no paid additions.

## Decisions to ask later (not blockers)
Phase 2: choose eventual deployment/access and authentication model, review target users and skill/occupation depth, obtain latest MBIE CSV through an authorized means, decide salary data source semantics, then consider additional user-approved sources and AI. Never position aggregate gross earnings as individual or occupation salary.
