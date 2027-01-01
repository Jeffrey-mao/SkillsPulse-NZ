# Phase 10 validation / 第十阶段验收

Phase 10 continues the exact accepted Windows 0.9 commit 8e4a723f8faa44c5c806788ef0c31f3414e05d5f. The user directly reported a blank saved-baseline selector and unintuitive metric/industry filters, and asked for professional enterprise-style usability. This release addresses those defects first, then reduces local recovery and language-setting friction. It remains a reviewed local analytical product, not a hosted public production service.

## Direct user-experience acceptance

**Actual prior Phase 9 reproduction** (disposable data, actual Chrome):

- Empty selected workspace: saved baseline dropdown contained zero options.
- Persisted verified comparison-only workspace: still zero options.
- Persisted eligible verified numeric observation: one option after reload.
- Prior metric search within a selected publication/group/metric returned zero on unemployment or Chinese manufacturing even though relevant official series existed in other selections. An English Manufacturing query matched the current industry/filled jobs series.

The user’s live personal workspace was not inspected, so the precise cause of their reported blank selector is not assumed. Actual isolated reproductions establish the UI weakness. See phase10-watch-baseline-reproduction.json, before/after screenshots and [feedback workflow](PHASE10-UX-PREFERENCES.md).

**Corrected application**:

- The selector cannot appear silently blank. Distinct reasons identify empty, comparison-only, unavailable, unverified or legacy workspaces; a specific refresh and Ask/Save or switch-workspace path is visible. For a verified saved observation the selector and preview show its exact value, quarter, adjustment, publication, source/licence links and direct keyboard focus to the original evidence card.
- Actual official example persisted 2025 Q3 NZ unemployment 5.3%, source and precise quarter. The existing threshold 5.5% compared with the latest reviewed 5.7% correctly shows crossing.
- Catalog-wide bilingual discovery chooses the exact publication/metric/industry/adjustment; e.g. cross-source unemployment 5.7, manufacturing hourly pay, historical MBIE construction advertisement index 201.23 and same-vintage manufacturing 197.59. Explicit search scope, reset/retry, partial-catalog error, stale chart clearing/export protection; see [indicator discovery](PHASE10-INDICATOR-DISCOVERY.md).
- Professional KPI-first dashboard shell, exact active release name alongside summary, compact typography, sticky section navigation with current location, responsive forms, stronger primary action hierarchy and optional quick-start. Visual improvements captured before/after, desktop and mobile.
- Local language and guide preferences survive actual desktop restart on another loopback port; previous workspace/watch state unchanged. No private questions persisted.
- Combined backups and printable evidence briefs support all named workspaces and threshold watches. A separate pristine profile can review and explicitly restore, but existing files cannot be overwritten. Cancel invalidates approval; wrong confirmation is disabled. The two-file journal rolls back incomplete exact bytes and fails closed if mismatched or unsafe. Actual browser downloads and restores, API injected failure/restart tests validate the scope; no power-loss or simultaneous old-version writer guarantees.

## Executed actual verification

| Scope | Result |
|---|---|
| Full integrated Python unit/API | 197 tests passed, no skips/failures, 203.500s; final package fixture separately repeated, passed, not an additional distinct test |
| Prior actual Chromium regression | Phase1–7: 10/11/13/14/12/11/8, previous comparison/maintenance: 7/10, previous observed-change/watch: 8/8. All final runs pass; old heading and different-port default-language assertions were updated to deliberately verify the new product title and persisted locale, not weakened data/error checks. |
| Deep public source reconciliation | Seven reviewed releases, 576 series, 37,081 observations, 2,839 explicit missing values; complete integrity and raw reconciliation pass |
| Final direct user-feedback + delivery browser | 10 groups passed; actual Chrome, keyboard, persisted fixture, source preview, injected 503/retry, stale evidence unavailable, downloads, explicit recovery and changed-port local state persistence |
| Final actual indicator discovery browser | 9 groups passed; source scope, bilingual manufacturing/industry/metric selection, exact old comparison, catalogue and trend error recovery, keyboard/mobile |
| Preferences unit and real HTTP | 3 tests passed, local schema/atomic stale protection |
| Combined backup / recovery unit and HTTP | 11 tests passed including new canceled-preview invalidation; earlier 23 workspace/watch contracts passed with integration |
| Isolated synthetic tenant backup/recovery | 65/65 including 4 entirely new recovery scenarios and 16 persistent HTTP contract repetitions; no failures/errors/skips |
| Actual optional local AI | Verified pinned model+runtime SHA after reset, 5 desktop model, 7 actual model API, 13 model-configured Chrome groups passed, no paid or external inference |
| Actual browser accessibility | 31 selected axe-core 4.10.3 WCAG2/2.1 A/AA rule groups each for final Chinese desktop and 390px mobile; zero detected violations; color-contrast manual category remains. Keyboard and OS reduced-motion media preference exercised. Not complete accessibility certification. |
| Actual local performance | All 7 catalogue sources / 576 series 143.65ms, local preferences GET 1.47ms, combined recovery status 3.96ms, mixed 32 requests / 8 workers zero errors, p95 100.39ms; not corporate network SLA |
| Packaging exclusions | Extended positive data allowlist excludes preferences, recovery journal, watch/board data, maintenance files; focused actual packaging test 12.096s |

The isolated enterprise pilot's synthetic logical backup validates exact tenant, caller-held ephemeral HMAC, tamper/ACL/no-overwrite, separate restored HTTP gateway and audit checkpoint continuity. Source global audit rows are not exported as tenant data. Real SQLite failure rolls back with original source untouched; no actual customer, real IdP or production/public service is involved. See [tenant recovery pilot](PHASE10-TENANT-RECOVERY-PILOT.md).

## Public-source audit and delivery boundary

The repository is publicly viewable by express owner choice; this does not grant a new software licence or authorize hosted/public service. The scoped candidate tracked/addable file audit checked credential-form patterns, private identity/path patterns, known local state filenames, private/database/model/media binaries. No matches were detected in the source candidate. This is a supporting heuristic audit, not proof of absence of every possible secret. Public aggregate official source attribution and third-party rights remain explicit. The Windows positive data allowlist includes only the reviewed active database and seven raw official inputs; no QA user state, preferences, watches, backup journal, real credentials, optional model or isolated pilot runtime is bundled.

## Independent native Windows acceptance checklist

1. Verify final staging manifest, SHA and native **four** x64 launchers. Use an independent Unicode/space staging path and fresh temporary state; preserve existing installed 0.9 and personal files.
2. Actual native SkillsPulse.exe launch, loopback collision fallback where suitable, correct latest reviewed dates/national metrics and improved visual dashboard.
3. Actual Chrome with disposable state: new empty baseline shows explicit state, persisted comparison-only shows correct reason, numeric saved evidence shows full 5.3% and exact source; click/keyboard navigates to saved card. Search bilingual cross-release unemployment, manufacturing, construction; same-vintage comparison remains correct; recover from filter/error as feasible.
4. Actual local preference switch and guide toggle persist across different-port restart; actual workspace/watch file hashes unchanged. Download combined JSON and print HTML. Existing data protected; explicitly preview and then restore only to separate pristine profile; verify both state files and old source bytes. Never restore into the user's real state.
5. Actual native Maintenance EXE remains independent, prevents operations while main DB leased, safe authenticated quit. Main/maintenance shortcuts and public Git fast-forward only after actual Windows acceptance; do not expose local state publicly.

Cloud verification does not claim physical Windows/phone acceptance, real corporate identity/provider integration, customer data, or production deployment readiness. Remaining business requirements include approved IdP, TLS, access governance, disaster recovery, monitoring/SLO, controlled customer pilot and independent acceptance.
