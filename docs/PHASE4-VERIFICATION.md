# SkillsPulse NZ · Phase 4 acceptance report

**Status:** a tested candidate increment, not certified production readiness. Phase 3 baseline `8e7c104e406a3f351986a3b863784e9833b0af5b` is retained. Results below were reproduced on 1 January 2027 NZDT. No paid service, personal information, public deployment or new unreviewed raw data was used. Windows final native packaging, actual local browser and final distribution are independent acceptance gates.

## 1. Implemented and checked

- Windows x64 portable Python 3.14.11 runtime pinned to publisher SHA-256; native GUI Start / Stop / optional AI C# launcher, authenticated local instance, dynamic loopback port collision recovery, safe bounded diagnostics. User can extract whole folder then double-click, without system Python or opening CMD. Optional local AI downloads must be separately verified and are not silently initiated.
- Official national labour market summary; four exact published indicators with data date, measurement unit, and evidence entry. Bilingual responsive layout and navigation, error/retry, comparison constraints, visible local diagnostics. No artificial extrapolation or extra combinations.
- Publisher/region disambiguation, quarter and adjustment parsing, tamper/stale signed evidence export, local AI selects only allowable evidence. Source facts remain deterministic SQL output even when model unavailable.
- Bounded HTTP workers, strict request validation, lease-protected read-only ordinary local workflow, stale database detection, bounded public aggregate caching. No persisted questions or personal analytics; locally generated random desktop control secret is not exposed through UI.
- Repeatable reviewed data rebuild, prior snapshot backup, every cell revisited independently. Three next official planned releases distinguished from publication candidates. No future data silently acquired or activated.

## 2. Final cloud regression evidence

| Check | Result |
|---|---|
| Python unit/integration/API test run | **59 passed / 0 failed** (28.436 s) |
| Phase 1 actual Chromium flow groups | **10 passed**, 0 page errors and unsolicited external requests |
| Phase 2 actual Chromium flow groups | **11 passed**, 0 page errors and unsolicited external requests |
| Phase 3 actual Chromium rules-only flow groups | **13 passed**, 0 page errors and unsolicited external requests |
| Phase 4 real desktop entry + Chromium flow groups | **14 passed**, 0 page errors and unsolicited external requests; launch 0.408 s, first KPI render 0.310 s |
| Real Qwen CPU model HTTP/end-to-end checks | **7 passed** (separate optional model harness) |
| Real-model browser flow groups | **13 passed** |
| Desktop entry with actual Qwen model test | **5 passed**; startup 2.204 s; three questions 1.904, 1.062, 1.694 s; signed exports verified, unsupported request declined before inference, stopped cleanly |
| Deep raw-data audit | **576 series, 37,081 observations, 7 active releases; 2,839 suppressed retained null; no integrity/foreign-key/mapping/numeric/period errors** |
| Actual isolated rebuild and restore preparation | **PASS:** 7 release IDs and all 37,081 cells reconciled again, prior backup SHA exactly matched original bytes; original working data untouched |
| Calendar read-only discovery | 3 dates checked, all not due at 2027-01-01 (29 Jan, 3 Feb, 11 Mar); no import |
| Concurrent load | **32 HTTP requests / 8 workers, 0 failures**; total 90.41 ms; p50 18.29 ms / p95 29.51 ms |

Counts are test or flow groups, not unique assertions, production traffic or proof of every possible behavior; some overlapping baseline tests are rerun intentionally. Browser environment: official Linux Chrome for Testing Headless Shell 159.0.8154.112 with Playwright (actual browser, not screenshot-only). 390px viewport has no horizontal document overflow; not a physical phone test. Initial 32-request load timed out at 10 seconds before bounded immutable-snapshot single-flight caching; final identical workload passed. First uncached national KPI request 80.64 ms, quality 106.95 ms; warm p95s 1.58–2.86 ms. No production SLA. SHA-verified Qwen2.5-0.5B-Instruct Q4_K_M (491,400,032 bytes, Apache 2.0) real CPU llama.cpp model, selected evidence only; no external inference provider. Model runtime not included in portable staging. See [LOCAL-AI.md](LOCAL-AI.md). This test is real inference, but not open-ended predictive or financial advice.

## 3. Independent Windows real-device pretest and correction

The separate authorized Windows test verified the first complete staging archive's 91 manifest files and all 92 ZIP entries, 3 native x64 EXEs compiled with the installed Windows .NET Framework C# compiler, system-independent embedded Python 3.14.11, and paths containing Unicode and spaces. Start ~0.983 s to authenticated local ready, four exact published headline values (5.7%; 66.4%; NZ$44.86; 2,270,691), duplicate launch reuses the same local URL; stop clean. AI EXE with no model continued rules-only and did not download. Initial collision test with an exclusive port 8765 dummy exposed Windows-specific error 10013. Fixed via restricted preferred-port fallback (`WSAEACCES`/`WSAEADDRINUSE` only on Windows; choose loopback port 0), plus bounded lifecycle diagnostics for Pythonw.

The actual Windows module-patch retest passed: `SkillsPulse.exe` reached verified instance in 1.037 s, on alternate loopback port 2833, exact headline values, duplicate same URL, stop clean, original dummy remained connectable, local log confirmed fallback error 10013, ready, reuse and stop_confirmed; no path, token, question or URL was logged. Patched desktop module SHA-256 `fc211cc983e38b20394f7b039d5470a7c5c9e7f5ee6b438da81b8b7aace6620b` is exactly retained in final staging.

**What is not yet asserted:** the full final Windows staging archive must be independently recompiled/retested on the user's Windows machine before replacement, including real default-browser launch/recovery; no SmartScreen or code-signing acceptance guarantee and no physical Windows model test. Package is unsigned, portable, x64 only. No public release or multi-tenant hosting.

## 4. Method, tool use and next phase

Real execution in this phase: Python unittest, Git, SQLite, Playwright plus official Chrome for Testing, genuine CPU llama.cpp/Qwen, direct Linux/Windows native launcher verification, SHA-256 ZIP and independent source reconciliation, browser screenshot inspection, benchmark. TDD red/green and systematic debugging were applied (initial regression failures then targeted fixes and 59 green); ECC-style source/quality/security review and Grill Me-style product acceptance questions were applied as methods. This report does not claim invoking those external plugins themselves in the Linux cloud. Previous pinned upstream workflow research is in [TOOLS-AND-PHASE1.md](TOOLS-AND-PHASE1.md).

Next priority: (1) independent final Windows portable acceptance and user feedback; (2) customer/pilot workflow and structured reports across public aggregate data, accessible UX and error recovery; (3) organizational authentication, least-privilege RBAC, enterprise-grade service host/TLS, versioned audit record without personal data, tested backup/restore and security/UAT; (4) scheduled publisher metadata review and versioned reviewed refresh, plus properly licensed expanded skills sources. Detailed actual local model/desktop compatibility must be tested separately. Enterprise readiness requires user acceptance, accessibility/security review, operational support and organization-specific requirements, not merely passing more unit tests.
