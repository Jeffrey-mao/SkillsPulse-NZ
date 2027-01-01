# Phase 10: isolated tenant recovery and audit checkpoint lineage

**Synthetic experiment only.** Not imported into the desktop application, not
a production service, not a real-account backup or a new HTTP route. Only a
trusted synthetic fixture operator can call these Python functions. Existing
Phase 5–9 authenticating HTTP and role/tenant enforcement are unchanged.
Dependencies: Python stdlib and existing optional PyJWT/cryptography; no paid
service or network other than disposable local HTTP.

## Scope and procedure

1. A trusted test process supplies a separate, generated 32-byte backup
   integrity key (not the synthetic JWT signing key). Backup reads one requested
   tenant's boards and shares through tenant-scoped SQL under the existing
   directory lock and one SQLite read transaction. The canonical JSON envelope
   is HMAC-SHA256 authenticated with domain separation. It includes an explicit
   schema, tenant and random snapshot identifier. It contains scoped synthetic
   board IDs/titles/owners/shared-subject IDs, not credentials, role directory,
   tokens, signing keys, or any other tenant's records. The format is plaintext
   authenticated data, **not encryption**.
2. The separate trusted source checkpoint is signed in the same read
   transaction and linked to the exact backup digest. It contains the global
   anonymized Phase9 audit high-water sequence, count of retained rows, and
   SHA256 of canonical retained events. Raw events, actions, subjects, paths
   and claims are not included. It is intentionally NOT bundled as tenant data:
   Phase9 audit has no tenant attribution, and global metadata must not be
   distributed to tenant users. This experiment's trusted operator has full
   fixture access; the checkpoint is a separately handled artifact.
3. Restore verifies HMAC, exact expected tenant, scope, version, checkpoint
   linkage, strict unique fields, canonical encoding, duplicate IDs/ACL, and
   bounded archive (2 MiB/1,000 boards/1,000 shares per board). Membership
   and JWT trust are independently supplied by the trusted fixture; retained
   ACL alone confers no access. The source database is never changed.
4. A unique sibling temporary SQLite file is created, populated through the
   existing transactional Phase9 initialization, and checked for relational and
   SQLite integrity, exact board/ACL equality and an empty audit sequence.
   Publication uses an atomic no-replace hard link on the supporting local
   filesystem. Existing/symlink targets are rejected and a publication race
   cannot replace an existing file. Filesystems without hard-link support
   fail closed. Temporary database is removed in the ordinary success/failure
   paths. The target is independent, with no shared mutable source state.
5. A distinct authenticated recovery receipt links the source archive and
   checkpoint to a local target-path binding (HMAC, no raw path) and a new audit
   segment starting at sequence zero. Once HTTP operations occur, a distinct
   authenticated destination checkpoint links to that receipt and summarizes
   the new segment. Verification checks all signatures and linkage, and
   returns explicitly separate source-global and destination-segment scopes.
   It does NOT claim source audit rows were copied into a tenant database,
   source/destination sequence numbers form one continuous ledger, or
   source history can be reconstructed beyond retained digests.
   The receipts/checkpoints are caller-held bytes, not inserted into SQLite,
   so they need independent trusted storage if used beyond the test. The
   path binding is not an immutable database identity, and anyone with the
   HMAC key can forge envelopes. No external timestamp or immutable audit
   authority is present.

## Verified actual results

Command (Phase10 checkout):

`python -m unittest tests.test_tenant_recovery_phase10 tests.test_persistent_tenant_phase9 tests.test_tenant_http_observability_phase8 tests.test_tenant_http_pilot_phase7 tests.test_identity_harness_phase6 tests.test_enterprise_policy_phase5 -v`

**65/65 passed, zero failures/errors/skips, 6.639s** (20 Phase10 class methods:
16 Phase9 methods rerun plus four additional recovery cases; 45 earlier
isolated regression methods). Python 3.12.16/SQLite 3.55.0/PyJWT 2.13.0/
cryptography 50.0.0. Actual TCP/HTTP requests ran on 127.0.0.1 ephemeral ports.

- Created and shared a board by authenticated HTTP, and read another
  tenant's board; generated one tenant's backup. No other tenant title/ID or
  owner/credential/key in the archive. New database retained scoped ACLs but
  rejected viewer editing and cross-tenant read, enforced revocation, and
  reopened in a new gateway/listener with the board intact. Source anonymous
  audit high-water/count 3 and destination independent high-water/count 5
  verified by the signed chain. Wrong-target checkpoint rejected; tampered
  receipt and destination checkpoint rejected; backup/restore routes 404.
- Invalid archive/checkpoint signature, wrong tenant/key, unrelated snapshot
  checkpoint and pre-existing target rejected, with prior target bytes intact.
- Even authenticated archives containing a board of another tenant, duplicate
  board IDs or duplicate share IDs rejected before creating a target.
- Injected a failure inside the actual SQLite initialization transaction after
  the first board insert; no destination or staged file remained, source
  authenticated HTTP read was unchanged, retry without fault succeeded.

## Limits before a production trial

No real users, customer identities, organization data, externally stored
backup, secure key custody, encryption, cross-machine key transfer, remote
deployment, Windows or separate-process crash/power-loss test, disk-failure
or durability SLA, disaster recovery timing, or user-facing restore was
verified. This is a scoped logical backup, not a full database image or
complete historical audit recovery. SQLite's existing bounded row retention
remains logical not secure erase. The hard-link operation is no-replace, not
a proof of directory filesystem durability under power loss. The trusted
process can still lie or alter local files, and no automatic reconciliation
detects pre-checkpoint database tampering. Production recovery would require
independent audit/key protection, encryption and retention policy, verified
storage/operating-system permissions and recovery testing, real identity
provider, secure deployment, and explicit authorization.
