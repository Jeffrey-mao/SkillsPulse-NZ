# Phase 5 Windows listener correction | Windows 端口所有权修复

**Release gate:** original Phase 5 commit `6573d7f5a666fa9bfa2f3c2c83953382dd87256b` was a candidate only, not an accepted Windows installation. The following correction supersedes that candidate's Windows readiness. Existing Phase 4 stable desktop and workspace/data remain untouched until the corrected full archive passes independent acceptance.

## Genuine issue and fix

Independent Windows tests started two isolated candidates. The original Python `HTTPServer.allow_reuse_address=True` enables `SO_REUSEADDR` on Windows, where overlapping listeners can bind the same address and port. Both candidates logged ready on 8765 but their bearer control requests returned HTTP 403; a foreign/other instance could receive the candidate's request. This was confirmed through direct Python harness as well as real native launch. The old launcher recorded ready before performing a live authenticated self-check. The result was **reproducible failure**, not a cosmetic issue.

- For Windows only, force `allow_reuse_address=False`, `allow_reuse_port=False`, and set `SO_EXCLUSIVEADDRUSE` on the socket before binding. If exclusivity is unavailable, fail safely. Existing Linux listener behavior remains unchanged. Windows normal or exclusive listener ownership is not bypassed; known collision codes 10013/10048 permit fallback to a fresh loopback-only port. The listener must never interfere with an unrelated application.
- Start the candidate's server thread; verify its own bearer-controlled ping **twice consecutively**, exact app, protocol, random instance, version and model state. Only then publish `state.json`, emit `ready`, and open browser. No redirect or proxy accepted. A failed candidate closes only its own bound server object, releases its DB lease, and if a preferred fixed port was attempted, retries dynamic loopback once with a **fresh random instance and secret**. No process force-kill, port takeover or false ready state. Dynamic failure leaves no ready state.

Exact patched source SHA-256: `skillspulse/server.py` = `af4ea16a5940ee4f7c65ea5e9b26a8781de918fa5e49016ad3fbaf7501d7a8a4`; `skillspulse/desktop.py` = `1a53ef73ae10f0a34680c5d837c6f6968960aa6748cb703786542b625e737e38`.

## Independent actual Windows patch checks (not final whole archive)

With a true normal `SO_REUSEADDR` listener bound to 8765, temporary exclusive patch native start **1.08 s** on another loopback port **6839**; all four official KPIs exact, authenticated stop, existing dummy still accepted a connection. A subsequent dummy exclusive bind returned WinError 10048 consistent with port occupancy/TIME_WAIT, and app independently selected **6848**, authenticated and stopped. No interference with existing Phase 4 or unrelated processes.

The **exact two-module patch** above was then tested on Windows through actual native EXE + Chromium in separate QA area: native app **0.992 s**, alternate port **9951**, official NZ unemployment **5.7%** saved; second-tab stale revision rejected; construction/manufacturing comparison fixed to **2025-Q4**; actual JSON backup **657 bytes** and Markdown report **3,648 bytes** verified, no original question in backup. Fully stopped, restarted on a different localhost port and verified both cards restored, authenticated stop. Occupied 8765 remained untouched. No production files or real workspace modified. Whole corrected final staging requires another independent native/Chrome check before desktop shortcut and private GitHub release.

## Cloud correction regressions

Initial regression red (missing exclusive/verified launch contract), then 5 targeted checks passed: require exclusive flag and disable reuse, normal/reusable pre-existing actual socket remained connectable, independent actual services cannot share preferred port or accept another bearer, failed handshake releases owned server/DB, and failure of both preferred/dynamic candidates never publishes ready or descriptor. Full suite after fix: **76/76** unit/API/integration tests, including all Phase 5 workbook and Phase 4 controls; baseline accessibility findings, official data and decision UI unchanged.

This is a local security and reliability correction. It does not constitute external service/customer production security certification. Corrected archive retains Phase 4 and initial Phase 5 candidate history; only corrected commit is eligible for release after Windows acceptance.

All real Chromium browser suites were repeated with corrected listener: Phase 1/2/3/4/5 **10 / 11 / 13 / 14 / 12 groups passed**, zero detected page exceptions or unintended outside requests, including actual desktop shutdown/restart and durable workspace. Real ceiling load of 40 saved items again verified, **8 workers / 32 requests / 0 failures / P95 186.27 ms**, 41st rejected without rewriting. Independent deep raw and SQLite reconciliation again **576 series, 37,081 cells, seven releases, 2,839 suppressed null**, no changes. The Phase5 automated accessibility result remains prior candidate 0 detected violations with two machine-incomplete categories because no UI code changed in this correction (physical phone/screen reader certification still not claimed).

Actual optional pinned Qwen CPU model also repeated after correction: desktop 5 groups (startup 2.016 s, three signed report and source cases, authenticated stop), real model API 7 checks and Chromium 13 groups. No paid inference, no generated statistical values, and real Windows model remains separate.
