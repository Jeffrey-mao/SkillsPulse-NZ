# Phase 7 verification / 第七阶段验收

## Scope and release status

Phase 7 continues the accepted 0.6 baseline `aa0a1897498e1fd2771d126c5d2b75894d65e319`. This cloud candidate was tested through its actual local desktop web entry and maintenance CLI, with disposable state. It requires independent Windows native packaging and acceptance before replacing a user's desktop or syncing a release tag. No public deployment, customer data, paid services or Codex are required. The standalone enterprise HTTP pilot is deliberately excluded from the Windows runtime and is not a production identity or hosting service.

本阶段增加可追溯的数据更新检查、候选差异审核、明确激活/回退、安全诊断，以及隔离的企业权限 HTTP 验证。保留原有个人工作区，不制造新闻或最新统计，不把预定发布日当成实际发布日。云端实际测试已完成；Windows 真机最终验收由发布负责人独立完成。

## Evidence and results

| Verification | Actual result |
|---|---|
| Complete Python unit/API suite | 114 tests passed, no skips, 135.681s |
| Positive Windows data packaging allowlist | 1 separately executed test passed, 12.037s. Total 115 unique tests (not one combined run). |
| Actual Linux Chrome, prior journeys 1–6 | 10 / 11 / 13 / 14 / 12 / 11 groups passed |
| Actual Linux Chrome, Phase 7 | 8 groups; no page errors and no unsolicited external requests |
| Isolated real maintenance CLI | 7 groups; exact original and displaced database bytes preserved |
| Enterprise identity and tenant boundaries | 11 new real HTTP tests + 8 identity and 4 policy tests = 23 passing, included in unit count |
| Real pinned CPU Qwen2.5-0.5B via llama.cpp | 7 model, 13 model-browser, 5 desktop-entry checks passed; source-bound evidence selection only |
| Actual automated axe-core 4.10.3 | 30 passes and no detected violations on English desktop; 30 passes and no detected violations on Chinese mobile. Each has one manual color-contrast category; no full conformance claim. |
| Deep reconciliation | 7 sources, 576 series, 37,081 observations, 2,839 explicit missing values; SQLite integrity OK, zero foreign key/data errors |
| Mixed local HTTP performance | first freshness read 107.75ms; no-due check 2.06ms; warm p95 1.61ms; diagnostics 1.4ms (7,790 bytes); 32 requests / 8 workers, zero failures, p95 96ms |
| Existing board capacity benchmark | 12 boards, 480 reverified distinct references; import 513.38ms, board switch p95 70.29ms, 32 requests / 8 workers zero failures, p95 394.44ms; 13th board rejected without mutation |

Browser flows exercised the first screen's data vintage, source and planned dates; keyboard-only explicit no-due check; actual safe diagnostic download; temporary 503/recovery; Chinese 390px viewport without horizontal overflow; actual desktop restart on a different port preserving both source-check state and workspaces while leaving database bytes unchanged. The package test exercised the actual build data-copy function with stray backup, receipts, board files and unknown raw material, verified only the database and seven approved raw artefacts copied, and checked preservation of the source.

Real CLI exercised staging separate from active, review of actual pinned data, rejection of activation without a receipt, reviewed activation preserving exact previous bytes, reviewed rollback preserving both known-good backup and displaced bytes, deep audit, and reviewed no-logical-change repair. Original/restored SHA256: `d2071f5fdc9c3a19e9a3bec23a4b7113d739e3b91b121c56949032f214984ec7`. Candidate and displaced SHA256: `8657a6832e8964a06c83d276788b6d206134a25575414483523e6813e7b3067f`.

## Data and privacy scope

Current snapshots are official aggregate datasets, not live vacancies. Latest included quarter is September 2026, newest included release 8 December 2026. MBIE historic subsets end December 2025. See [data-operations guide](PHASE7-DATA-OPERATIONS.md) for primary publisher sources and planned dates: MBIE quarterly 29 January 2027, Stats NZ labour market 3 February 2027 and business employment data 11 March 2027. No newer real release was imported. The January 1 actual no-due check made zero external requests. Due-release detection and blocked upstream responses are synthetic fixtures and never demonstrate actual future publications. Refresh activation only accepts known release parsers, complete reviewed input by default, and an exact independently persisted receipt. Rollback of an older fully verified pinned subset is explicitly marked and requires the same review. Data-changing operations are operator CLI only.

Diagnostics excludes private workspace titles/references, original questions, credentials, paths and port numbers. Package staging permits only the seven reviewed raw inputs and active database, not local state, receipts, backups, models or pilot keys. The isolated HTTP experiment uses real signed RS256 synthetic credentials and explicit authorization checks for two fictional tenants; no real users, external identity provider, durable tenant data, public service, proxy/TLS, or production security approval were involved.

## Windows acceptance checklist (pending independently)

1. Verify final ZIP manifest and native EXE compilation SHA; install to a distinct candidate path, leaving 0.6 and desktop state intact.
2. Actual Windows desktop EXE start/authenticated native readiness, Windows loopback conflict handling/fallback, real browser rendered overview and provenance; repeat startup reuses verified server.
3. In a disposable state only, exercise check/no network before due, diagnostic download (confirm temporary private board name excluded), existing workspaces, authenticated stop and actual restart recovery.
4. In disposable copies only, optionally stage/review/activate refusal without receipt/activate with receipt/rollback/deep audit and confirm byte hashes and no effect on active user's files.
5. Only after the actual Windows checks pass, promote the private release and update the desktop shortcut; preserve the prior version.

No new physical Windows or phone test is claimed here. Real official future release handling requires known source parser adaptation, fresh independent verification and an explicit operator review; actual corporate pilot additionally requires approved identity provider, transport security, persistent tenant isolation, backups, accountable operator roles, monitoring and user acceptance. Local cloud timings are measurements, not network SLA.
