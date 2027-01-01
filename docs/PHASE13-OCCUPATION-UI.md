# Historical occupation profile: Phase13 verified UI

The route `#occupation-title` is a separate optional Census profile rather
than a quarterly metric. It starts from Overview or guided analysis, lazy loads
the reviewed catalogue, searches original ANZSCO level-four names or exact
four-digit codes, and selects one region of usual residence and optionally a
second region for the **same occupation on 7 March 2023**.

The displayed count is of employed usual residents aged 15+, combining the
published sex-at-birth total. Suppressed data stays unavailable, not zero.
No comparison adds overlapping geographic scopes, ranks current hiring demand,
predicts demand, reports salaries, or treats a single Census date as a trend.
The source title, licence, published-as-supplied caveat, reference date,
attribution, original links are visible, with full attribution, checksum and caveats in an expandable provenance section. Census data was rated
moderate quality, with 16.3% imputed and values randomly rounded. English
and Chinese navigation/controls explain limitations; original names are
retained; occupation keyword searches use the original English names, four-digit numerical code, or a bounded set of Chinese navigation keywords for common occupations. These hints never rename official categories. When selection changes the exact old evidence and
exports are cleared. Profile/compare CSV is downloaded only after the server
recomputes and verifies the displayed evidence digest; mismatches and failed
fetches do not retain a downloadable stale result.

## Actual browser verification (independent Phase13 UI + combined backend)

Parent real server and occupation service, tenant agent real parser and
independent pinned Census database/CSV (not a mock) were copied to the
independent UI checkout. Browser command:

`SKILLSPULSE_CHROMIUM=/path/to/chrome-headless-shell python tests/browser_occupation_phase13.py`

**PASS in 3.126s**, 1360×920 and 375×820. No captured page errors or remote
requests. Real official aggregate evidence and actions:

- Keyboard open occupation view from Overview, lazy catalogue returns 358
  codes, 17 geographies, 291 confidential cells. Search original software
  term and exact ANZSCO 2613 code; Waikato 2,286 and New Zealand 38,946.
- Two actual digest-bound CSV downloads. Both contain 2023-03-07 and pinned
  raw SHA-256 d502ab394f2e3677adc969f9a71a7684aee5cddab7c0ba23ae23f8243e8388e5,
  exact occupation/region values and selected comparison rows.
- Language switch, selection clearing, actual confidential source count read
  from verified local public raw CSV, shown unavailable not zero.
- Aborted actual profile request using browser interception clears old
  evidence and retry succeeds. 375px guide panel remains within viewport.
- Existing quarterly count remains 2,270,691 and selection is unchanged.
- Desktop/mobile screenshots saved in the independent UI artifacts directory.

This validates the actual local data path and UI; final integrated and Windows
acceptance remain separate release steps.
