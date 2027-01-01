# Reviewed threshold follow-up / 已审核数据阈值关注

A local analyst can keep a decision evidence reference and explicitly compare the latest safe approved observation against a personally selected level. No web requests, background poll, scheduled job, notification service, forecasting, real-time vacancy feed, external email or paid model is used.

## User flow

1. Ask an official statistical question or choose an already saved, verified numeric observation in the current Decision Workspace. Save the exact observation to that board if not yet saved. Comparison evidence, missing/suppressed baselines, damaged evidence and unmigrated legacy boards cannot create a watch.
2. In **Review threshold watches** (审核阈值关注), select the saved baseline, review the unit/quarter and choose **At or above** or **At or below**. Enter the threshold in the original source unit (e.g. 5.5 for 5.5%). Save the rule explicitly.
3. The application independently re-verifies the frozen baseline against its exact release and evidence digest, looks for the active reviewed source for the same dataset and exact series ID, and requires unchanged measurement identity (metric, group, unit, adjustment, label, caveat, statistical dimensions; provenance locator can differ). It uses the latest published record, not the nearest numeric substitute; missing/suppressed records remain unavailable.
4. A crossing means the baseline did **not** meet the selected condition and the newer latest reviewed comparable observation **does**. If the condition already held at baseline, it is explicitly shown as already met, not a crossing. If no later reviewed quarter is present, it is not called a crossing, even if the level is currently met. This does not infer a path across intervening quarters, a newly published release or causal change.
5. Use **Review latest approved snapshot** to recompute from the active local data; a new comparison is meaningful only after an actual independently reviewed source activation. Watches also reopen as read-only computed evidence when the dashboard starts, with no external check. If measurement or evidence is incompatible/unavailable, no numeric alert is fabricated.
6. Download the evidence-bound Markdown threshold brief. It records the original and current periods, observed values/status, exact source SHA and evidence SHA, rule and coverage; a stale digest or missing local session token cannot export. Remove a watch with a separate explicit confirmation.

## Actual example

From the already published, reviewed Stats NZ labour-market snapshot: New Zealand seasonally adjusted unemployment rate was 5.3% in 2025 Q3 (revised) and 5.7% in 2026 Q3 (final). A saved 2025 Q3 baseline and an at-or-above 5.5% rule show a crossing. A saved 2026 Q3 baseline and the same rule show no newer quarter. This is an analysis of two historical values, **not** a statement about employment data from 2027 or a newly arriving alert.

## Storage and compatibility

Rules (maximum 24) store only exact official reference, baseline evidence digest, threshold/operator, creation timestamp and deterministic ID. No user prompt, calculated observations, board name, tokens or credentials are persisted. On return, the current app displays the time when the browser last received a successful local review in the current session (UTC); that does not represent a source publication, publisher check or persisted user review history. During a failed or pending review, numeric results are withheld until retry succeeds. Changing the exact baseline or unit clears the entered threshold. Rules are independent of the selected workspace.

The independent, versioned `watch-v1.json` uses a bounded schema, atomic replacement and OS-backed lock plus optimistic revision; existing `workspace-v1.json`, `workspaces-v2.json` and exports stay unchanged. Other versions ignore this new file; retain it with the separate local data backups. A corrupt file is not overwritten, so preserve it and restore a separately verified local backup manually with the app stopped. It is excluded from Git, portable package and safe diagnostic exports. The app stores language preference locally independently of the listener port; both languages remain available. This does not change saved rules or board data.

Display receipt is a local equality check, not a publisher signature or proof against arbitrary tampering with the local installation. All threshold values are explicit and a crossing is descriptive, not a recommendation or prediction. Package and maintenance verification govern exact approved source activation. Tests use disposable copies only, and synthetic injected missing/measurement-change fixtures are explicitly not real official published releases.
