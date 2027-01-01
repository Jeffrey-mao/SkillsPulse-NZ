# SkillsPulse NZ · Phase 5 verification report

> Original Phase5 candidate Windows acceptance failed; the [Windows listener correction](PHASE5-LISTENER-CORRECTION.md) supersedes candidate readiness and provides updated 76-test result and actual Windows patch proof. This original candidate report is retained as historical evidence.

**Status:** verified cloud release candidate, Windows native final packaging/actual desktop installation remains an independent gate. Date: 1 January 2027 NZDT. Immutable Phase 4 baseline `bf06229ddebafbfad308dfd8be19c4d8d22b585e`; new changes are incremental, not a rewrite. No paid services, external inference, real company/personal data, public deployment or change to SpeakUp. Licensed aggregate statistical source snapshots are unchanged.

**中文摘要：** 本阶段重点解决“查完数据以后无法保存、恢复与形成决策简报”的问题。现在可将已核验的官方观测值、同口径对比保存至本机工作区，退出/换端口仍可恢复；可下载含数据来源、季度、单位、局限与摘要校验的简报，并通过严格核验合并备份。已出版共同季度才可保存，不显示未经核验的数字。实际测试发现未来无数据可保存、文字对比度不足、损坏文件与双窗口冲突等风险，逐一修复。此软件仍是本地单用户、可验证的专业原型，不能宣称已经企业生产部署。

## 1. Actual product workflow

- Explicitly save the displayed published observation or like-for-like comparison, with exact original release/series/common quarter. A saved board does not rely on previously generated wording or raw query; only exact references, evidence digest and timestamp are persisted. No silent update to the latest publication or model-generated numbers. Unpublished future common quarter cannot save; published suppressed remains null.
- Workspace survives actual desktop process stop/restart and changed localhost port. Capacity 40, idempotent duplicate saves, confirmation/cancel, stale revision conflict protection, safe corrupt-storage preservation, revision-bound reports, explicit verified backup merge. Attributions and original source URL, source and evidence SHA, source status and caveats shown. JSON backup is minimal; any unavailable exact release/digest causes whole import refusal. No auto-deletion or upload.
- Chinese/English UI, visible responsive evidence cards, skip navigation, clear errors and retry. Separate local state outside application folder; no persistent prompts, passwords or personal analytics. Local board is not encrypted and same-user local processes remain trusted. See [decision workspace](DECISION-WORKSPACE.md).
- Enterprise architecture/threat boundaries and an isolated deny-by-default role-policy prototype using synthetic identities only. Four role-policy contract tests are included in the unit total. No actual users, authentication, hosted tenancy, public endpoint or organization production deployment; see [enterprise pilot plan](ENTERPRISE-DEPLOYMENT-PLAN.md).

## 2. Actual final cloud testing

| Check | Actual result |
|---|---|
| Python unit/API/integration | **71 passed / 0 failures** (33.639 s) |
| Phase 1/2/3/4 actual Chromium groups | **10/11/13/14 passed**, 0 script exceptions, 0 unsolicited outside requests |
| Phase 5 actual desktop entry decision workflow | **12 passed**, 0 page errors, 0 outside requests, actual restart at new port |
| Actual model validation | **7 passed** real Qwen model API cases; **13 passed** real model browser flow groups |
| Desktop genuine Qwen local CPU | **5 passed**, start 1.885 s; query latency 1.835, 1.135, 1.757 s; all three source-linked signed exports, unsupported refused before inference, clean shutdown |
| Data audit | **576 series / 37,081 observations / 7 verified official releases**; 2,839 suppressed null, no new unsupported values; deep original-source reconciliation |
| Actual maximum workspace load | **40 items all reverified**, import 45.64 ms; initial full read 20.09 ms; warm p50 23.73 ms, p95 121.29 ms; 41st item refused without changing saved bytes |
| Concurrent board/overview stress | **32 requests / 8 workers, 0 errors**, P95 189.49 ms, total 439.72 ms; full 40-item source-linked report 21.66 ms / 52,492 bytes |
| Prior API performance check | 32 mixed requests / 8 workers, **0 errors**, P95 26.89 ms |
| axe-core actual Chromium automated WCAG A/AA | English desktop 31 rule groups and Chinese 390px 32 rule groups pass; 0 detected violations on both; 2 incomplete machine-review categories per view |

Counts are test/flow/rule groups (intentional baseline overlaps), not all assertions or proven production reliability. Environment: actual official Chrome for Testing Headless Shell 159.0.8154.112, Playwright, isolated Linux desktop launcher; genuine pinned 491,400,032-byte Qwen 0.5B GGUF and authentic llama.cpp CPU runtime. No production SLA or physical mobile device, customer load, Windows real model, organizational penetration testing or screen reader certification. The automated accessibility audit initially found 11 contrast nodes per view; fixed and verified 0 detections. Incomplete automated categories are `aria-prohibited-attr` and `color-contrast`, explicitly requiring manual review. No implication of full accessibility conformance. Axe separate open source tool (MPL-2.0), version/integrity instructions are in [workspace documentation](DECISION-WORKSPACE.md); no test dependency or model weights shipped.

## 3. Testing approach and security findings

Real executed tools: Python unittest, SQLite, Git, Playwright actual official browser, verified Qwen/llama.cpp, **axe-core actual automated accessibility engine**, SHA/CRC and workload. Initial five red API tests confirmed feature absent; then green. A later red regression reproduced unpublished future quarter comparison being accepted, and the correction passed both API and real browser test. Optimistic revisions and export checks prevent stale tabs silently overwriting/exporting a different board. Malformed, duplicate, cross-origin, missing-token, bad-digest and corrupted-local-document paths fail without overwriting. A 41st card is refused. No raw query or CSRF token persisted/exported. Superpowers TDD/systematic-debugging, ECC security and Grill Me product-review principles were used as methods; the external plugins themselves are not claimed as invoked in this cloud environment.

## 4. Independent Windows acceptance checklist

Phase 4 final whole archive was independently tested on authorized Windows including exact four national indicators, duplicate launcher, exclusive port fallback, genuine Chrome and no-model fallback; stable desktop shortcut remains recoverable. Phase 5 must be compiled and independently tested on Windows before shortcut update. Verify package runtime checksum and all manifest entries, three real native x64 EXEs, final version 0.5. Use a **separate temporary state directory** (`SKILLSPULSE_STATE_DIR`) and actual Windows Chrome with actual native launcher; save exact Q3 national unemployment 5.7%, an industry comparison, export/backup, stop and restart; verify state and source values are retained at a new port. Exercise duplicate launcher, port conflict, stale revision and explicit backup merge. Do not modify a user's real saved board in testing; source data/state in new version installs stay separate; older verified install retained for rollback. No paid runtime/model downloads; optional model setup remains separately documented/gated. Native binaries are unsigned unless independently signed.

## 5. Next practical phase

Multiple named decision boards with traceable comparison/time-series exports (CSV/printable brief), improved manual accessibility and cross-session language preference; data-source refresh with explicit review; a real authenticated private organization pilot only when membership, identity, tenant isolation, least privilege, backup/restore, observability, licensing, independent security and UAT have been validated. Continued iteration should use real customer decision tasks, not accumulate feature count. No public release or broad real customer data collection without separate approval.
