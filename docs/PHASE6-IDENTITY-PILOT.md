# Phase 6 isolated identity and tenant authorization experiment

**Status: test harness only. Not a hosted application, not OIDC integration, not production sign-in or a customer-ready security boundary.**

The Phase 5 pure authorization policy has now been exercised behind a functional, in-memory identity verification gateway in `experiments/identity_harness.py`. No desktop service code imports it, no server or socket is opened, and the evaluation does not use real identities, credentials or enterprise/customer resources. No tokens or keys are persisted or committed.

## What it actually does

- The harness accepts a synthetic bearer credential and uses PyJWT to verify an RS256 signature with one independently configured RSA public key. Issuer, one exact audience, public key and key ID are pinned. It does not trust keys or algorithms supplied in the received token.
- It requires subject, expiry, issuance/not-before times, issuer, audience, JWT ID and client identifier; it rejects expired/not-yet-valid credentials, excessive lifetime, invalid claim types and any JOSE header outside the narrow synthetic access-token profile, including a mismatched type/key ID or remote-key header. The tokens generated in tests use `at+jwt`; this is a restricted pilot profile, not a conformance claim to RFC 9068.
- A verified token produces only an issuer/subject identity. Tenant and role claims in even a signed token do not authorize operations. The trusted synthetic membership directory resolves current roles by issuer, subject and requested organization. A trusted test provisioner can revoke or downgrade memberships, and the same previously signed token immediately loses the removed permission on the next operation.
- Every board operation scopes lookup to the pair (organization, board ID), then checks the existing deny-by-default owner/share authorization policy. Duplicate board IDs across two organizations cannot bypass that scope. Unknown and prohibited resources return the same generic authorization denial. The actual in-memory create/read/edit/share/export/delete/list operations enforce permissions rather than merely reporting a hypothetical role decision.
- Viewers can read owned/shared boards but cannot export/edit/share/delete/create; analysts and managers can edit only owned boards, and may export boards shared with them. The isolated organization admin can list member subjects in its organization but is not implicitly allowed to access boards. Sharing is owner-only and limited to currently provisioned subjects in the same organization. A gateway input cannot set a board's owner or tenant metadata. The returned view excludes the internal share ACL.
- A single in-process lock protects membership resolution and scoped operations from each other within this harness. It does not model an external database, real concurrent instances or distributed revocation.

## Reproduction

From the repository root, use a separate development environment with the reviewed evaluation dependencies already installed:

```text
python -m unittest tests.test_identity_harness_phase6 -v
```

The tested environment has PyJWT 2.13.0 and cryptography 50.0.0. These are test-only dependencies, not a new portable desktop dependency. The isolated suite generates two ephemeral 2048-bit RSA signing-key pairs using cryptography, then produces/validates synthetic signed tokens via PyJWT. If the optional dependencies are absent the test module explicitly reports skipped; that does **not** count as security verification. Production dependency review, scanning/locking and version selection are separate requirements.

The suite exercises an authorized owner workflow; viewer, manager, admin, and unshared role boundaries; duplicate-ID cross-tenant/direct-object references; signed forged tenant/roles and unsupported payload fields; membership revocation/downgrade with a still-signed token; failed malformed, tampered, expired, future, overlong, missing-claim, wrong-audience/issuer, wrong-type/key, and unknown-subject cases; unsigned, wrong-algorithm and untrusted-key attempts; uniform object denial and revoked share targets. It verifies protected state remains unchanged after denied actions.

## Primary references

- [PyJWT 2.13.0 API reference](https://pyjwt.readthedocs.io/en/2.13.0/api.html): signature/claim checks, explicit algorithm allow-list, required claims, issuer, strict audience and expiry validation.
- [IETF RFC 8725 sections 3.1, 3.8–3.12](https://datatracker.ietf.org/doc/html/rfc8725#section-3): algorithm/key verification, issuer/subject and audience checking, explicit JWT type and mutually exclusive token validation rules.
- [IETF RFC 9068 sections 2.1 and 4](https://datatracker.ietf.org/doc/html/rfc9068#section-4): access-token type and resource server verification profile; the synthetic harness demonstrates selected controls only.
- [cryptography RSA key generation documentation](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/rsa/): test fixture key generation and public key objects.

## Remaining production gates

The harness does not perform OIDC discovery, key rotation, JWKS validation/caching, real user sign-in, MFA, IdP session revocation/introspection, audience/scope governance, client registration, HTTP status middleware, database tenant constraints, distributed transactions, audit/retention, rate limiting, hardened TLS, real organizational membership provisioning, disaster recovery, or protected secret management. The deliberately strict synthetic token format is not guaranteed compatible with other identity providers. There is no replay store or sender-constrained token mechanism; a valid synthetic bearer remains acceptable until expiration or loss of current membership. There is no production deployment or independent penetration test.

A hosted pilot would need an approved actual organization's established identity provider and vetted framework, managed key/discovery policy and appropriate OAuth access-token validation, server-side tenant data constraints, expiry and revocation policy, transactional authorization at each resource boundary, independently tested real HTTP and multi-process isolation, audit and operational controls. No public deployment or actual credential handling is authorized here. The portable Windows application remains a single-user localhost prototype.
