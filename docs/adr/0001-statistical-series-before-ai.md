# ADR 001 — reliable data before AI
Status: accepted for Phase 1; reversible product assumptions

Question: do we model a person, job ad, or published labour indicator? Published series only. No private or scraped job listings.
Question: is index direction a count? No; preserve measurement units and publisher series semantics.
Question: can region, industry and occupation be arbitrary crossfilters? No; enumerate only publisher-provided series and supported groups. Never infer unsupported combinations.
Question: how does a new release replace history? Artifact-specific hashes are recorded; the latest explicitly imported full release replaces its active dataset atomically; prior release snapshots/observations remain queryable by retained release key. Same hash re-import is idempotent, invalid import rolls back.
Question: how do we handle blanks and suppressed values? Preserve original status; expose null, never zero, and retain provenance. Duplicate series/period rejects import.
Question: how do we support deployment? Local Python HTTP+SQLite initially; no remote writes, no auth or multi-user claim. Default loopback; user can later approve deployment and access model. Bilingual navigation; original publisher labels remain unchanged.
