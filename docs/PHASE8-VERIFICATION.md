# Phase 8 verification / 第八阶段验收

Phase 8 continues the accepted native Windows 0.7 and Git commit `4b4939d81ce44d57c2c0a841268946e244a59d45`. Changes are limited to SkillsPulse NZ; no Codex quota, paid service, public deployment or real customer data was used. This cloud candidate requires independent native Windows compilation and acceptance before promotion.

本阶段针对非技术企业使用者：独立的中英文数据维护界面、精确候选审核、明确审批和安全回退；按共同季度对比真实数据，并绑定导出证据；隔离式企业权限服务增加安全监控和限制测试。没有实际企业客户或公网服务，仍不是已经完成企业生产部署的系统。

## Actual executed evidence

| Scope | Result |
|---|---|
| Full Python unit/API suite | 132 tests passed, no skips, 195.721s; 5 already-counted affected cases repeated after final hardening, also passed |
| Prior actual Chromium user journeys | Phase1–7: 10 / 11 / 13 / 14 / 12 / 11 / 8 groups passed; zero page errors or external requests |
| Maintenance API and safety | 4 focused tests passed; final affected test rerun 39.533s, including exact cancel/receipt/lease/backup |
| Real maintenance desktop and Chrome | 10 distinct groups passed; zero JavaScript errors, zero external requests |
| Maintenance automated accessibility | axe-core 4.10.3 selected WCAG2/2.1 A/AA: 27 passes each on English desktop and Chinese 390px mobile, zero detected violations or machine-incomplete categories (not full conformance) |
| Comparison and digest-bound CSV | 7 focused real data/API tests, 7 actual Chrome groups; zero page errors/external requests |
| Isolated enterprise authorization and observation | 29 tests passed, 0 skips; six new actual HTTP limit/observability tests |
| Real optional Qwen CPU | 5 actual desktop entry checks, 7 actual model API checks and 13 model-configured Chrome groups; pinned weights and runtime hashes independently reverified after cloud reset |
| Package data boundary | Extended test actual data staging passed (12.807s); no operational snapshot/receipt/workspace/unknown raw inclusion |
| Mixed actual local HTTP performance | First comparison 14.42ms, digest-bound CSV 2.03ms / 3889 bytes, 32 requests / 8 workers 0 failures, p95 306.79ms |

The repeated model runs remain source-bound evidence selection, not broad generative forecasting. Runtime is llama.cpp b13876 and Qwen2.5-0.5B-Instruct Q4_K_M; model and runtime are never bundled into the application or exposed publicly.

## Real maintenance journey

The separate local browser starts in an independently leased server. An actual running desktop prevented staging, and a duplicate maintenance launch was refused while the original authenticated session stayed valid. After the actual desktop command stopped, the console displayed the official release calendar and allowed a new candidate. The real candidate was reconciled and the active file remained unchanged. Actual receipt download had the exact current SHA and all seven sources. Wrong typed confirmation and actual cancel prevented edits; the exact reviewed activation preserved the previous file. The Chinese mobile rollback was reviewed and explicitly approved; the two preserved backup files had the original and displaced exact hashes and the restored active file matched the original. The quit action shut down the maintenance service and removed the ephemeral authenticated session record.

- Original/restored SHA256 `d2071f5fdc9c3a19e9a3bec23a4b7113d739e3b91b121c56949032f214984ec7`
- Candidate/displaced SHA256 `8657a6832e8964a06c83d276788b6d206134a25575414483523e6813e7b3067f`

All actual changes occurred on disposable copies. The active data calendar remains at the same approved vintage, 2026 Q3; no actual new quarter was imported. See [operator instructions](PHASE8-MAINTENANCE.md). This UI stages pinned data only; a developer still must verify any new official publication/source parser before preparing an update.

## Comparison and enterprise pilot

The user can select a genuinely published common quarter rather than guess a date; the latest and explicit manual future requests remain distinct. Published records and numeric values are counted separately, including suppressed values left blank. Current or historical export is matched to the exact rendered quarter and comparison evidence SHA, with genuine HTTP 409 on mismatch. Prior stored evidence hash remains unchanged; legacy direct CSV requests without a supplied digest are honestly marked unbound. See [comparison evidence guide](PHASE8-COMPARISON-EVIDENCE.md).

The isolated HTTP pilot was exercised with actual loopback requests against synthetic tenant identities. Fixed bounded status/reason counters and latency buckets record no raw tenant/board/question/path/credential content. Actual approved size boundary, invalid duplicate framing, partial-body/partial-header timeout, injected test transport exception and recovery were validated, without an HTTP metrics endpoint or production authentication claim. See [pilot report](PHASE8-HTTP-OBSERVABILITY-PILOT.md).

## Independent Windows acceptance before promotion

- Verify the complete staging ZIP SHA and manifest, compile **four** x64 native EXEs (`SkillsPulse.exe`, `Stop SkillsPulse.exe`, `SkillsPulse AI.exe`, `SkillsPulse Maintenance.exe`). Use an independent Unicode/space candidate folder, preserve 0.7.
- Test actual main native launcher, authenticated stop, installed desktop main browser, optional model fallback, and actual historical/latest comparison with digest-bound CSV.
- Test separate native maintenance launcher `--no-browser` (temporary authenticated session file in per-user state, directory `maintenance-session-<fingerprint(DB)>/state.json` with URL/token; normal invocation opens local browser). Use only a disposable packaged DB and a disposable state directory. Start actual main native EXE first; maintenance must block. Duplicate maintenance launch cannot replace session; stop main via actual Stop EXE; verify candidate, downloaded receipt, wrong confirmation refusal, cancel and explicit correct typed approval; verify old backup hash; review/confirm rollback and verify both backup SHA and active restoration; authenticated quit. Do not run any data-changing operation on user's real active DB or user board files.
- Verify the normal main desktop icon and its prior user workspaces remain intact after candidate acceptance; only promote/replace shortcut after verified Windows acceptance and private GitHub fast-forward. A separate optional maintenance shortcut can help discoverability.
- No physical Windows or actual customer device acceptance is claimed by cloud report. No production trusted IdP, real tenant persistence, TLS gateway, customer backup plan, operations SLO or user acceptance has been proven; those require a controlled future pilot.
