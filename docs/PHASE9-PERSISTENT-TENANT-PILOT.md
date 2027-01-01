# Phase 9 — synthetic persistent tenant and bounded audit pilot

**Experiment, not a product API or production deployment.** This extends the
Phase 5–8 tenant policy, pinned synthetic JWT verifier and disposable loopback HTTP
listener. It does not import into desktop runtime. No real users, passwords,
tokens, organizations, workplace records, remote listener, or public URL were
used. All credentials are freshly generated synthetic RSA test keys; the tests
use a temporary database deleted at completion. No new dependency is required
beyond previously optional PyJWT/cryptography and Python's SQLite module.

## Storage and decisions

- The trusted caller provides a disposable database path and an independent
  synthetic identity verifier and membership directory. HTTP cannot choose a
  database or mint a token.
- SQLite schema version 1 has composite primary keys `(organization, board_id)`
  and composite foreign keys for shares. Distinct organizations can have the
  same board identifier. Parameterized SQL selects only the requested tenant
  and board, or lists one tenant. Foreign keys are enabled per connection and
  deletion cascades to the shares. There is no unscoped data list or HTTP audit
  route. The old gateway's policy logic is reused without granting any new role
  or action. Sharing does not grant editing rights; an owner needs the existing
  analyst/manager role to edit. The synthetic directory is rechecked on each
  operation and is not persisted in the board database.
- A single transaction encloses the existing authorization check, requested
  changes, fixed-label audit record, and retention pruning; commit occurs before
  success can be returned. A savepoint discards any tentative changes on
  authentication/authorization denial and records the denial separately in the
  same transaction. Database/commit/audit failure does not return success.
  Connections are short-lived, with a 250 ms SQLite busy timeout and
  `synchronous=FULL`. Missing database operations open read/write only (no
  automatic creation), and unknown schemas/reseeding a database are rejected.
- The directory's existing lock covers the full transaction and serializes
  membership changes with requests in the test process. Re-opening uses a new
  gateway and listener over the same database. Membership is independently
  re-provisioned by the trusted fixture; removal takes effect on subsequent
  requests regardless of stored shares. All durable board/ACL data here is
  synthetic and stored in plaintext, not suitable for private customer data.

## Bounded audit

Only gateway operations that reach the authenticated-operation layer produce
audit entries: sequence number, a fixed allowlisted action (or `unknown`), and
`allowed`, `authentication_denied`, or `authorization_denied`. No identity,
tenant, resource ID, title, token, HTTP header/path/body, exception, or client
address is recorded. This is an anonymous operation history, **not** an
attributable security/compliance audit. Earlier parser and missing-auth-header
failures are counted through the Phase8 disposable aggregate telemetry only.
Successful operations and denied operations have audit transactions; database
failure can prevent any audit write, so absence of a record does not prove
absence of an attempt. No database failure retry happens at HTTP level; a
transport failure after commit may leave outcome uncertain to the client.

The latest N rows (default 128, configurable only at trusted construction
between 1 and 1024) are retained in the same transaction; reducing N at
reopen prunes accordingly. The retained rows remain after gateway/server
restart. Trusted test code may inspect detached snapshots, not via HTTP.
This is a logical row-count cap, not secure deletion, a byte-size guarantee,
tamper-evidence, time-based retention, or a durable production audit service.

## Actual verification

Command (in Phase9 source checkout):

`python -m unittest tests.test_persistent_tenant_phase9 tests.test_tenant_http_observability_phase8 tests.test_tenant_http_pilot_phase7 tests.test_identity_harness_phase6 tests.test_enterprise_policy_phase5 -v`

Python 3.12.16, SQLite 3.55.0, PyJWT 2.13.0, cryptography 50.0.0:
**45/45 passed, 0 failures/errors/skips, 5.799s**. This includes 16 tests of the
SQLite-backed gateway via actual HTTP (11 existing HTTP contract methods rerun
against SQLite plus 5 new cases), 6 existing telemetry methods, 11 original
HTTP methods, 8 identity and 4 policy tests.

New cases used real HTTP requests over 127.0.0.1 ephemeral ports:

- Created duplicate board IDs in two tenants with distinct titles; shared a
  board, deleted another, reopened database in a new gateway/listener, read
  preserved title/ACL, denied cross-tenant access, revoked memberships, updated
  and reopened again. A local database check verified the deleted board's
  shares were absent and foreign keys were intact.
- Audit record redaction and denied action codes; 10 additional actual requests
  pruned audit to 8 records, preserved after reopen; /audit returned 404.
- Injected a synthetic audit INSERT trigger failure; real HTTP PATCH gave
  generic 500, and the title was unchanged. Independently held an actual
  SQLite write lock; same generic 500 without changing the board. Both
  recovered with a healthy subsequent HTTP read and update.
- Temporarily renamed the only test database; HTTP failed generically without
  silently creating a replacement. Restored the database and verified the
  original state via HTTP.
- Refused reseed and incompatible schema without changing the latter.
  Earlier methods additionally exercised signed forged role claims, expired,
  tampered, unknown and unsigned credentials, cross-tenant resource access
  and membership enforcement against the persistent store.

All of this is local synthetic verification. No separate-process crash/power
loss, OS filesystem security review, real IdP, TLS, customer onboarding,
distributed membership consistency, concurrency/load SLA, database backups,
or real organization authorization has been verified. The existing stdlib HTTP
listener is test-only, not a production API server. Before an enterprise trial
the actual infrastructure, least-privilege database credentials, encryption,
durable externally protected audit, backed-up migrations, monitoring, and
operational failure/recovery must be designed and separately verified.
