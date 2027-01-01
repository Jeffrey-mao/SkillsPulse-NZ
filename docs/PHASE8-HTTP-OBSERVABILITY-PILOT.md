# Phase 8 — synthetic HTTP observability and verified defensive limits

**Status: disposable loopback test fixture, not a production API, monitoring system, complete HTTP security review, or customer tenancy deployment.** This builds directly on the [Phase 7 HTTP tenant authorization experiment](PHASE7-HTTP-TENANT-PILOT.md), existing Phase 6 signed synthetic identity gateway and Phase 5 policy. The desktop service and actual local workspace data are not part of this experiment. No new dependency, hosted account, network service, customer credential, database, or public listener is introduced. The already installed PyJWT 2.13.0 and cryptography 50.0.0 remain optional experiment-only dependencies on Python 3.12.16. No keys/tokens are written to disk; test signing keys are ephemeral, synthetic and generated in process.

## In-process observations, not a customer endpoint

`experiments/tenant_http_pilot.py` preserves the Phase 7 `running_pilot(gateway)` context manager yielding `(host, port)`. Its sibling `observed_pilot(gateway)` binds the same loopback-only ephemeral IPv4 listener, yielding `(host, port, telemetry)`. The authorized test harness can call `telemetry.snapshot()` in the **same Python process**, including after the context stops. It is a detached copy, not live mutable server state. No HTTP route such as `/metrics` exists. New invocations have their own zeroed counters, no cross-fixture aggregation. Existing signed bearer policy, tenant/object authorization and response projection are unchanged.

Snapshot schema version 1:

| Field | Meaning |
|---|---|
| `handled_connections` | Completed one-request handler attempts, including accepted handlers that close without a response. Excludes time waiting in the accept backlog. |
| `statuses` | Exactly 16 predeclared HTTP status-count keys (200, 201 and the known error responses). Counts local response writes, not proof a client received a reply. |
| `outcomes` | Exactly 19 predeclared safe reason-count keys: one coarse reason per status, plus `no_response`, `transport_error`, `handler_failure`. Credentials that fail different verification rules share the same `authentication_denied` reason. No exception details. |
| `latency_ms_buckets` | Exactly 7 exclusive coarse duration buckets: ≤1 ms, (1,5], (5,25], (25,100], (100,500], (500,2000], >2000 ms. Handler elapsed monotonic time from start to finish includes its parsing/read/writes, not exact end-user or round-trip latency. No raw duration samples or wall-clock timestamps. |
| `saturated` | True after an attempted increment exceeded the positive 63-bit count bound (2^63−1). Counts stop increasing at that bound; conservation/additivity is then no longer guaranteed. |

The recorder maintains 16 + 19 + 7 metric counters and one total, not an event queue, request history, tenant histogram, raw latency list, or append-only record. Its key names are static; no untrusted strings become dimensions. Snapshot copies are lock-protected. Before saturation, the sum of outcomes and the sum of latency-bucket counts both equal the total; the sum of status counts plus the three no-status outcome counts also equals the total. No request path, method, URL, tenant, board ID/title, payload, header, JWT, claim, subject, credential, client IP/port, exception text or exact timestamp/latency is retained in these metrics. Underlying synthetic board projections are separate from the aggregate snapshot. Repeated varied malformed targets therefore cannot add new metric keys. The fixture still suppresses Python HTTP request logging. No collection is sent, published, persisted or exported automatically.

The local handler observes parser-level pre-dispatch status errors as well as routed requests. A connection closed by the parser on EOF/inactivity records `no_response`; detected transport failures and uncaught handler failures have their own static no-status categories. No mutation retry is added. A handler 500 response uses the pre-existing generic `Operation unavailable` body and the `operation_unavailable` aggregate outcome.

## Actual defensive-boundary and recovery checks

The mutation body cap remains 4,096 bytes and the parsed application header budget remains 16,384 bytes. Routed methods now also reject origin-form request targets over 512 bytes before route dispatch (414). Valid allow-listed resource paths fit under this budget. These are fixture-level rules, not a complete HTTP protocol firewall; the standard parser's own line/header limits still apply. Connection socket timeout remains 2 seconds of inactivity, not a total request deadline.

New actual HTTP test observations:

1. Known synthetic owner successfully reads and creates a board; invalid authentication returns 401, an unauthorized cross-tenant attempted edit returns 403 and the original board title remains unchanged. Method, route, and payload denials are counted with bounded static keys. Snapshot values are detached; markers embedded in synthetic bearer/path/tenant/board/title/body are absent from snapshots; `/metrics` is an ordinary rejected route. No arbitrary key is added.
2. A valid JSON mutation with trailing whitespace totaling exactly **4,096 bytes** succeeds; **4,097 bytes** returns 413, an oversized parsed header (>16 KiB) returns 431, an invalid 512-byte route is 404 and 513-byte target is 414. Actual duplicate `Content-Length` returns 400. A subsequent legitimate read succeeds and the rejected oversized update has not altered the existing board.
3. Sending a partial mutation body while announcing more bytes causes actual socket inactivity and a **408** static response, with recorded slow bucket. Sending an unterminated header block waits for actual parser socket timeout and silently closes; this is counted as `no_response` (not a fabricated 408). A subsequent valid request recovers and the earlier incomplete mutation has made no state change.
4. Actual unsupported TRACE (501) and `Expect: 100-continue` (417) parser denials plus abandoned socket (no status) are counted, produce no stdout/stderr logging, and do not prevent the next valid request.
5. An injected synthetic gateway exception is exercised by a genuine HTTP request: static 500, `operation_unavailable` count, no exception detail in response/metrics/logs, then a successful post-failure read. This is local test fault injection, not a real datastore outage.
6. Repeated actual requests with distinct invalid targets under a **test-only mocked cap of 3** verify saturation and fixed cardinality without trying 2^63−1 requests. A new independent listener is zeroed; the original listener remains usable after saturation.

## Reproduction and results

```text
python -m unittest tests.test_tenant_http_observability_phase8 tests.test_tenant_http_pilot_phase7 tests.test_identity_harness_phase6 tests.test_enterprise_policy_phase5 -v
```

Latest isolated execution: **29/29 test methods passed, zero skipped or failed, 5.212 seconds**, including **6 new Phase 8 actual HTTP methods**, 11 existing Phase 7 actual HTTP methods, 8 Phase 6 identity methods and 4 Phase 5 policy methods. Multiple subcases exercise actual TCP access, malformed responses, boundary sizes, fake signed claims, role/membership changes, timeout recovery and refusal to expose metrics. Counts are test methods, not a claim of exhaustive cases, throughput or a benchmark. The added timeout tests account for about four seconds of that test duration. Optional dependency absence is an explicit skip, never counted as a pass.

## Remaining limitations and release boundaries

No whole-request deadline, rate limiting, load/performance benchmark, concurrent-customer service, exporter, external collector, production operational alerting, user event logs, per-tenant audit trail, retained error detail, trace correlation, precise latency distribution or percentile/SLA promise. Transport-error counting exists but deterministic client-reset behavior has not been independently isolated in tests. The fixture is sequential Python `http.server`, and the socket idle timeout does not defeat a peer that sends data continually at a low rate. Aggregate counts alone cannot distinguish parser idle timeout from ordinary EOF, or prove receipt of a local response. No TLS, real token provider/customer sign-in, key rotation, cross-process shared revocation or durable data/tenant storage. No production deployment or personal data is authorized. A real approved tenancy pilot requires separately vetted production HTTP stack, identity, TLS, resource persistence and isolation, rate limits and total deadlines, distributed concurrency/revocation, privacy-governed telemetry/audit, availability controls, security review and real user acceptance.

Primary technical reference: [Python 3.12 `http.server`](https://docs.python.org/3.12/library/http.server.html) explicitly cautions against production use. [RFC 9112](https://datatracker.ietf.org/doc/html/rfc9112) provides HTTP message syntax and framing background; this fixture only tests a deliberately restricted subset. [Phase 7 primary references and limitations](PHASE7-HTTP-TENANT-PILOT.md) remain applicable for JWT verification and HTTP authorization.
