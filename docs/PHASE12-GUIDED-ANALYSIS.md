# Phase12 guided regional and industry analysis

A compact optional workflow uses existing reviewed local release/catalogue,
trend and comparison APIs. It does not introduce a second analytics engine,
make external requests, run AI, or create a new backend data model.

- Guided entry is routed as a single panel (navigation integration owns the
  Overview CTA). Catalogue fan-out is lazy on the guided route. It offers
  only active reviewed local release entries with published Region or Industry
  scope and catalogue observations. A measurement is bound to one release
  and the existing comparison signature: group, metric, unit, adjustment,
  geographic basis and survey. Peer choices are filtered to that exact
  signature. MBIE advertising index and annual-change reports are never
  treated as job counts, Stats NZ earnings or each other.
- Selecting a measurement/scope does not change the user's Explore selection.
  Review retrieves the exact series and optionally the two-series comparison
  from the existing APIs, shows latest published period and status, distinct
  shared comparison period, coverage, source title/publication date/link and
  publisher limitation. A single-quarter report is expressly not a trend.
  Missing source values remain unavailable, not zero; no demand prediction,
  causal inference or hiring advice is generated.
- Explicit Open original series/trend or Open exact comparison loads the exact
  series via the existing release selector. The comparison action selects the
  same compatible pair and shared published quarter, calls the existing
  comparison and checks the evidence digest. Saved workspaces are untouched.
  Users can continue with existing filters, period controls, CSV and saved
  evidence. Failed review is recoverable and does not mutate Explore.
- English/Chinese UI, keyboard action, responsive labels, and source text are
  retained. Original published definitions stay in English where applicable.

Actual isolated Chromium command in guide-only Phase12 baseline copy:

`SKILLSPULSE_CHROMIUM=/path/to/chrome-headless-shell python tests/browser_guided_phase12.py`

**PASS, 3.585s**, no page errors or external requests. Real official data:

1. Load default existing 2,270,691 national jobs, navigate guided (lazy),
   select Waikato/Auckland employee-location filled jobs, Actual, same
   Business employment data release, 2026-Q3 with numeric 2/2. Keyboard
   Review did not change existing Explore selection. Explicit Open Compare
   loaded exact pair in prior Compare UI.
2. Select Manufacturing/Construction QES hourly earnings, NZD per hour,
   2026-Q3, then explicit open trend loads exact manufacturing indicator.
3. Switch to Chinese, show original official source evidence with translated
   controls; switch back. Choose MBIE annual advertisement index change,
   one-quarter report; limitations visible and comparison disabled with no peer.
4. 375 px mobile viewport has no guide panel horizontal overflow. Real API
   request failure (aborted via browser test interception) shows a recoverable
   message, preserves active selection, retry succeeds. No synthetic numbers
   or external requests.

The isolated workflow test was followed by integrated Chromium acceptance using the actual Overview task-card keyboard entry and in-app navigation. This caught and corrected the pushState-versus-hashchange lazy initialization issue. Final Windows acceptance remains separate; no production claims are made.
