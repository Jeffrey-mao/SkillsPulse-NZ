# Controlled bilingual question and evidence report

Public seams: `answer(db, question)` → structured evidence/refusal; `GET /api/question?q=...` local-only; `GET /api/report?q=...` Markdown only if a source is identified. No raw SQL, shell, model, external network request, stored query, private record or personal suggestion. User inputs are not included in report, which is structured from published selection. All SQL stays existing parameterized query helpers; source data is treated as data only. Request max 400 input characters; explicit known aliases and conservative residual rejection.

Examples:
- “What is the latest unemployment rate in New Zealand?” → HLFS SA national 5.7% (2026 Q3), same series quarter change +0.1 percentage points.
- “怀卡托2026年第三季度失业率” → Waikato actual 6.3%, not SA and not a city-level estimate.
- “新西兰最新平均时薪” → QES mean NZ$44.86/hour, no occupation or median inference.
- “average hourly earnings manufacturing” → actual sectoral industry mean $41.65/hour, no individual salary.
- “Waikato job advertisement index” → actual historical December 2025 index 191.3; 2026 Q3 request explicitly unavailable.
- “招聘广告同比 奥克兰” → separate MBIE 2026 Q3 annual % report snapshot -2%; no index level or trend extrapolation.
- “median hourly earnings”, “doctor salary”, “Hamilton unemployment rate”, “Waikato manufacturing average hourly earnings”, arbitrary query SQL or multiple indicators/scope → honest refusal. Use published group labels for combined geography (e.g. Gisborne / Hawke's Bay); standalone place names cannot invent a series.
- One exact or latest published quarter only. Any explicit future/absent quarter does not silently substitute latest. Source status null/blanks never backfill. Suppression behavior tested via synthetic fixture; actual selected LMS subset has zero missing. Scope and adjustment defaults are shown; national SA for rates where applicable, actual regional or hourly rates. Same-series comparison uses percentage points for rates; actual earnings compared annually, ordinary-time gross mean not median, total earnings matching four actual quarters. Cross-series or mixed adjustment comparisons intentionally unsupported.

Report includes interpreted indicator, scope, adjustment/default, period, exact series ID/unit, observation/source status, same-series comparison only, release/date and source URLs/hash/licence/attribution/caveat. This is deterministic statistical reporting, not AI-generated advice, no model installed, no paid or remote inference.
