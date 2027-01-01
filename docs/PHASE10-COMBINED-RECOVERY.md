# Phase 10 — Combined local backup, reviewed restore and decision brief

The existing workspace JSON/CSV/Markdown/HTML exports and watch Markdown export are unchanged. This is a separate versioned backup for **all** named boards and the threshold watch rules. It contains bounded official-data references, checksums, timestamps, board names and threshold selections only, not questions, model prompts, cached AI text, credentials, or customer records. Board names are user-entered: review them before sharing a backup or decision brief.

## Workflow

1. Open the local Combined recovery panel. Its display receipt binds the current board/watch revisions, contents, and running source snapshot.
2. Export the versioned JSON via the display receipt, or download an offline HTML brief of all boards and threshold reviews. The brief includes verified source vintages, licences, attribution, evidence/source hashes, missing/unverified status and caveats. Print using the browser's Print function; A4 styles are embedded, no remote calls are required.
3. To restore, open a **pristine destination**: no existing v2 boards file, legacy v1 file, or watch file. A previously saved empty workspace is not treated as pristine. Existing work is never merged, replaced or deleted by restore. Do not manually remove existing production files; keep original state intact and choose a separate fresh state directory/profile.
4. Upload the local combined JSON and request a preview. It validates the strict schema, declared checksum, every saved evidence digest against its original local source, each watch rule's baseline digest and numeric value, and overlapping watch/workspace references. A watch can legitimately outlive removal of its original workspace item; that independently verified watch is counted as an orphan in the preview, not silently dropped. Missing or changed pinned sources block import rather than inventing values. The backup does not include the source database itself.
5. Explicitly confirm that exact displayed preview. Both files are restored with fresh local revision 1 and the original item/rule identities, timestamps and active board preserved. Unverified or changed data, a different backup or concurrent edit requires a new preview. The JSON checksum provides integrity detection, not proof of author identity or authenticity.

## Transaction and failure boundaries

The server uses the existing per-store in-process locks and OS-backed writer leases in watch→workspace→legacy order. Restore is refused unless both target files and the legacy file are absent. Before creating either target, the recovery module writes and fsyncs a bounded transaction marker containing only the target-path fingerprints and exact expected file hashes. Each file is written to a temp file, flushed and synced, then replaced. POSIX directories are also synced; Windows file flush and replacement are used, but this implementation does **not** claim formally verified power-loss durability on Windows filesystems.

The marker is removed only after both files have been placed and source consistency rechecked. Ordinary failures roll back only transaction-created bytes. On the next server startup, a remaining marker causes rollback of only exact matching created files; a mismatched file or malformed marker is preserved and the service fails closed. Existing unrelated files are never deleted. Workspace and watch reads fail closed while a marker exists. The guarantee is for cooperating current-version SkillsPulse processes and tested injected failures/restarts, not simultaneous edits from older versions, administrator tampering, arbitrary writer processes, network filesystems, or physical storage faults.

Recovery is explicit and local-only: no auto-restore at startup, no public endpoints, no background upload, no remote backups, no multi-user production deployment. A rollback of an interrupted restore is not a successful restore; select the same backup and preview it again.

## API

- `GET /api/recovery`: current `csrf`, `workspace_revision`, `watch_revision`, counts, `migration_required`, `empty_target`, `display_digest`.
- `GET /api/recovery/export?format=json|html&digest=...`: requires `X-SkillsPulse-Recovery-CSRF` with this session token; refuses stale display receipts.
- `POST /api/recovery`: same header and JSON body `{action:'preview', backup_text:'...', display_digest:'...'}`; returns counts including `orphan_watch_count`, `backup_digest`, `display_digest`, and session-bound `preview_digest`.
- Explicit commit repeats the same backup and display receipt with `action:'commit'` and `preview_digest`. Returns new status and `restored:true`. The preview performs no writes to either state store.

The public source data is not packaged by this feature. External privacy restrictions, real enterprise authentication and operational recovery policies remain out of scope. Validate backups on a separate local profile with the same reviewed source set before relying on them.

The visual console requires a checked acknowledgement and the exact text RESTORE. A canceled preview is invalidated in the server session; a re-review issues a fresh preview credential. This is local operator confirmation, not a signature or external identity assertion.
