# Phase 7 — disposable HTTP tenant authorization pilot

**Status: isolated synthetic HTTP test fixture only. Not a product API, OIDC login, real customer tenancy, deployable server, or a production security certification.**

Phase 7 adds `experiments/tenant_http_pilot.py`, a narrow HTTP adapter over the existing Phase 6 `PilotGateway` and Phase 5 deny-by-default policy. It now exercises bearer authentication and resource authorization over actual TCP/HTTP requests. It does not import the desktop app, access SQLite/customer files, issue tokens, store credentials, or open a public endpoint. Importing it has no network side effects. The context manager binds only IPv4 loopback `127.0.0.1` on an OS-selected ephemeral port. It has no configurable host or port, avoids hostname resolution, and stops and closes the listener when the test context exits. Neither the experiment nor its optional dependencies belong in the portable runtime.

## What it actually tests

- **Authentication:** PyJWT verifies RS256-signed short-lived synthetic test credentials with the independently configured RSA public key, issuer, audience, key ID, explicit `at+jwt` type, required claims and time checks. Cryptographic verification is not implemented by the HTTP layer. Invalid, missing, duplicate, expired, future, tampered, wrong-issuer/audience/type/key, unsigned, HS256 and untrusted-key credentials are denied. No credentials are issued over HTTP. No keys, bearer values or personal identities are written to disk.
- **Tenant and object scope:** URL tenant and board IDs are requested scope, not authority. The gateway re-reads current trusted membership on each request and uses `(organization, board ID)` as the resource key, including when different organizations use the same ID. Signed client role/tenant claims have no authority. The same still-signed bearer loses access immediately after synthetic membership revocation or downgrade. The test provisioner alone can change membership; no public member-management endpoint exists.
- **Role and data boundaries:** actual owner create/list/read/edit/share/export/delete, viewer read-only on owned/shared boards, manager export on permitted boards but no editing another owner's board, separate organization-admin member listing without default board access, rejected cross-tenant sharing or direct-object access, and equal generic denials for unknown versus prohibited board IDs. Current trusted membership is required for a share target. The HTTP response projects only organization, board ID and title for boards; no internal sharing ACL is exposed. Tests confirm denied changes leave original state intact.
- **HTTP boundary:** HTTP/1.1 direct programmatic bearer requests only. Require exactly one literal loopback `Host` with the selected port; reject Origin, cookie and client forwarding/role/tenant identity headers. Routes and methods are allow-listed, using only restricted ASCII synthetic identifiers and the exact origin-form request target; no absolute target, slash alias, query, fragment or percent-decoding. Reject conflicting/duplicate framing, request transfer or content encoding, Expect, missing/nonzero inappropriate body length, duplicate token/content type, invalid media type, malformed UTF-8/JSON, duplicate JSON keys and non-finite values. Mutation bodies require one JSON object with only the precise string field(s) permitted by that method. Application body limit is 4,096 bytes; application header budget is 16,384 bytes; per-connection socket timeout is 2 seconds. The base parser also has its standard line/header parsing limits.
- **Safe responses:** no default HTML request-error reflection or raw exception details, no request/credential logging, static errors, `401` Bearer challenge, equal `403` for known/unknown disallowed objects, static `404`, route `405` with Allow, appropriate `400`/`413`/`415`/`417` for rejected requests, `Cache-Control: no-store`, JSON content type, no CORS response, no sniffing, and connection close after each response. Raw duplicate headers and actual HTTP/1.1 requests are exercised in tests; closing the test context disconnects that listener. No retry of mutations on transport errors.

## Experimental HTTP contract

Prefix: `/v1/tenants/{tenant}` (the endpoint is deliberately inaccessible outside the synthetic localhost test process's machine).

| Method | Relative resource | Request body | Successful response |
|---|---|---|---|
| GET | `/boards` | none | permitted board list (200) |
| GET | `/boards/{board}` | none | permitted board (200) |
| POST | `/boards/{board}` | `{ "title": "Synthetic brief" }` | created board (201) |
| PATCH | `/boards/{board}` | `{ "title": "Updated synthetic brief" }` | edited board (200) |
| POST | `/boards/{board}/share` | `{ "share_subject": "synthetic-viewer" }` | board projection (200) |
| GET | `/boards/{board}/export` | none | permitted board projection (200) |
| DELETE | `/boards/{board}` | none | deletion acknowledgement (200) |
| GET | `/members` | none | authorized test organization member identifiers (200) |

Bodies are sent only with one `Content-Type: application/json` and explicit `Content-Length`. Successful results are wrapped in `{"data": ...}`. These routes expose only synthetic in-memory board titles and member identifiers, **not actual Phase 7 workspace documents or real exports**.

## Reproduced verification

From the Phase 7 repository root, run with the already installed, separately reviewed development dependencies:

```text
python -m unittest tests.test_tenant_http_pilot_phase7 tests.test_identity_harness_phase6 tests.test_enterprise_policy_phase5 -v
```

Final isolated execution: **23 tests passed in 0.506 seconds**, comprising **11 new actual HTTP test methods**, 8 existing identity gateway methods and 4 existing policy methods. The actual HTTP suite includes denied subcases for malformed framing, duplicate credential/headers/JSON, invalid path/host/origin, forged/untrusted auth, cross-tenant and direct-object operations, and checks that the underlying authorized state did not change. These are observed test-method counts, not an assertion that all possible HTTP/security cases were examined. Environment: Python 3.12.16, PyJWT 2.13.0 and cryptography 50.0.0. Tests generate ephemeral RSA 2048-bit signing keys only in process memory. Missing optional libraries explicitly skip test import; skipped cases must not be counted as successful verification. No paid API, network identity provider, external service, real account, or production user data was required.

## Remaining gates and limits

This implementation uses Python's `http.server` solely for the disposable, single-process test fixture. It is sequential and not hardened for network traffic; socket timeout and size bounds are not a denial-of-service defense. There is **no TLS** (synthetic local-only bearer transport), no real IdP/OIDC configuration, key rotation/JWKS, real membership provisioning, distributed revocation/session management or token replay/sender constraints, real workspace/customer resource integration, persistent tenant-isolated store, database transactions, multi-process concurrency, rate limiting, production audit/retention, independent penetration test, package-level dependency security review, hosted deployment, or actual end-user acceptance. A machine-local process could connect to a running synthetic listener; local binding does not itself provide identity, and valid synthetic credentials are required. Test code must never be used with actual credentials or exposed through forwarding/proxy/tunnel. A valid bearer can remain usable within the test profile until expiry or loss of trusted membership. We verified selected controls at the HTTP boundary using real TCP requests, not complete HTTP standard conformance or production security readiness.

For an approved real hosted pilot use a production-reviewed API framework, TLS/identity middleware and established organization IdP, managed OAuth access-token profile and key/discovery/revocation strategy, per-resource tenant authorization at the persistence boundary, transactional consistency and audit controls, and independent multi-tenant security and operational acceptance testing. The existing single-user Windows desktop service stays separate and unchanged by this experiment.

## Primary technical references

- [Python `http.server` 3.12 documentation](https://docs.python.org/3.12/library/http.server.html): the standard module supplies HTTP fixture infrastructure, and Python cautions that it is not intended for production security.
- [PyJWT 2.13.0 API reference](https://pyjwt.readthedocs.io/en/2.13.0/api.html): signature and claim verification, independently configured algorithm allow-list, issuer and audience validation.
- [IETF RFC 9112, HTTP/1.1 message syntax and framing, sections 5–6](https://datatracker.ietf.org/doc/html/rfc9112#section-5): header and framing background; this fixture deliberately accepts a substantially narrower subset rather than claiming RFC conformance.
- [IETF RFC 8725](https://datatracker.ietf.org/doc/html/rfc8725#section-3) and [RFC 9068](https://datatracker.ietf.org/doc/html/rfc9068#section-4): JWT verification considerations and access-token profile background used in the Phase 6 synthetic gateway.
