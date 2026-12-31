# ADR 0004: Reliable local desktop and evidence export

**Decision:** preserve the independently licensed official aggregate snapshot; ship a portable Windows x64 launcher and optional model separately from data. Do not expose the demonstration HTTP server externally.

**Evidence:** use a short-lived authenticated local instance with OS leases and exact readiness matching; reuse only a matching instance; never force-kill arbitrary processes. Recover from a bounded Windows port collision, then bind loopback dynamically. Use an optional verified small CPU model as evidence-focus selector, not as a statistical source. Bind exports to a canonical result digest and a per-instance HMAC for exact focus integrity.

**Data:** freeze the loaded reviewed snapshot, reject external changes, cache bounded public aggregates only, and use staged, hash-pinned deep reconciliation before atomic activation. Official release discovery is advisory.

**Alternatives rejected:** opaque one-file launcher fetching dependencies, automatic unreviewed dataset ingestion, ungrounded model numbers, remote server exposure without identity and security controls, paid inference requirement, and storing user prompts or local model tokens in diagnostic telemetry.

**Consequences:** a portable full folder is required, not a standalone executable. Desktop binaries are unsigned unless separately signed and reviewed. Rules remain available without the optional model. Future multi-user production requires organizational identity, RBAC, hardened service infrastructure, privacy/backup procedures, observability, independent security and user acceptance testing.
