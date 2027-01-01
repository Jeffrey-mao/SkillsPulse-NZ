"""Trusted-process synthetic tenant backup experiment. No product or HTTP entrypoint."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import tempfile

from experiments.identity_harness import PilotBoard, _identifier
from experiments.persistent_tenant_pilot import PersistentPilotGateway, _Boards

MAX_ARCHIVE_BYTES = 2 * 1024 * 1024
MAX_BOARDS = 1000
MAX_SHARES_PER_BOARD = 1000
_DIGEST = re.compile(r"[a-f0-9]{64}")


def _key(key):
    if type(key) is not bytes or len(key) != 32:
        raise ValueError("A separate 32-byte synthetic backup integrity key is required")


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def _digest(value):
    return hashlib.sha256(value).hexdigest()


def _sign(kind, payload, key):
    _key(key)
    data = _canonical(payload)
    mac = hmac.digest(key, kind.encode("ascii") + b"\0" + data, "sha256").hex()
    result = mac.encode("ascii") + b"\n" + data
    if len(result) > MAX_ARCHIVE_BYTES:
        raise ValueError("Synthetic backup exceeds limit")
    return result


def _unique(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("Duplicate backup field")
        result[name] = value
    return result


def _open(kind, value, key):
    _key(key)
    if type(value) is not bytes or not 66 <= len(value) <= MAX_ARCHIVE_BYTES:
        raise ValueError("Invalid synthetic backup size")
    mac, _, raw = value.partition(b"\n")
    expected = hmac.digest(key, kind.encode("ascii") + b"\0" + raw, "sha256").hex().encode("ascii")
    if not hmac.compare_digest(mac, expected):
        raise ValueError("Invalid synthetic backup signature")
    try:
        data = json.loads(raw, object_pairs_hook=_unique)
        if _canonical(data) != raw:
            raise ValueError("Invalid backup encoding")
    except (ValueError, TypeError, RecursionError, UnicodeError):
        raise ValueError("Invalid backup encoding") from None
    return data


def _fields(value, keys):
    if type(value) is not dict or set(value) != set(keys):
        raise ValueError("Invalid synthetic backup schema")


def _summary(db):
    rows = db.execute("SELECT sequence,action,outcome FROM audit_events ORDER BY sequence").fetchall()
    seq = db.execute("SELECT seq FROM sqlite_sequence WHERE name='audit_events'").fetchone()
    return {"retained": len(rows), "high_water": seq[0] if seq else 0,
            "retained_digest": _digest(_canonical(rows))}


def _check_summary(value):
    _fields(value, ("retained", "high_water", "retained_digest"))
    if (type(value["retained"]) is not int or not 0 <= value["retained"] <= 1024
            or type(value["high_water"]) is not int
            or not value["retained"] <= value["high_water"] <= (1 << 63) - 1
            or not isinstance(value["retained_digest"], str)
            or not _DIGEST.fullmatch(value["retained_digest"])):
        raise ValueError("Invalid audit checkpoint")


def _serialize(board):
    return {"organization": board.organization, "board_id": board.board_id,
            "owner": board.owner, "title": board.title,
            "shared_subjects": sorted(board.shared_subjects)}


def _archive(value, expected_tenant, key):
    data = _open("tenant-archive-v1", value, key)
    _fields(data, ("schema", "tenant", "snapshot", "boards"))
    if (type(data["schema"]) is not int or data["schema"] != 1
            or not _identifier(expected_tenant) or data["tenant"] != expected_tenant
            or not isinstance(data["snapshot"], str) or not _DIGEST.fullmatch(data["snapshot"])
            or type(data["boards"]) is not list or len(data["boards"]) > MAX_BOARDS):
        raise ValueError("Invalid synthetic backup tenant or schema")
    boards = []
    ids = set()
    for item in data["boards"]:
        _fields(item, ("organization", "board_id", "owner", "title", "shared_subjects"))
        shares = item["shared_subjects"]
        if (item["organization"] != expected_tenant or type(shares) is not list
                or len(shares) > MAX_SHARES_PER_BOARD
                or not all(_identifier(subject) for subject in shares)
                or shares != sorted(set(shares))):
            raise ValueError("Invalid synthetic board/tenant")
        board = PilotBoard(item["organization"], item["board_id"], item["owner"], item["title"],
                           frozenset(shares))
        if board.board_id in ids:
            raise ValueError("Duplicate synthetic board")
        ids.add(board.board_id)
        boards.append(board)
    return tuple(boards)


def _source(value, archive, key):
    info = _open("source-checkpoint-v1", value, key)
    _fields(info, ("scope", "archive_sha256", "audit"))
    if info["scope"] != "fixture-global-anonymous" or info["archive_sha256"] != _digest(archive):
        raise ValueError("Checkpoint does not match backup")
    _check_summary(info["audit"])
    return info


def backup_tenant(gateway, tenant, key):
    """Return signed tenant-only bytes and a DIFFERENT trusted global audit checkpoint.

    Not a request handler or a user authorization mechanism. Intended only for the
    explicitly trusted synthetic fixture operator, after provisioning.
    """
    _key(key)
    if not isinstance(gateway, PersistentPilotGateway) or not _identifier(tenant):
        raise ValueError("Synthetic gateway and tenant required")
    with gateway._directory._lock, gateway._connection() as db:
        db.execute("BEGIN")
        # Scope is part of SQL, not post-export filtering.
        count = db.execute("SELECT count(*) FROM boards WHERE organization=?", (tenant,)).fetchone()[0]
        if count > MAX_BOARDS:
            raise ValueError("Synthetic backup board limit")
        excess = db.execute(
            "SELECT 1 FROM board_shares WHERE organization=? GROUP BY board_id HAVING count(*)>? LIMIT 1",
            (tenant, MAX_SHARES_PER_BOARD),
        ).fetchone()
        if excess:
            raise ValueError("Synthetic backup share limit")
        data = {"schema": 1, "tenant": tenant, "snapshot": secrets.token_hex(32),
                "boards": [_serialize(board) for board in _Boards(db).list_tenant(tenant)]}
        archive = _sign("tenant-archive-v1", data, key)
        checkpoint = _sign("source-checkpoint-v1", {
            "scope": "fixture-global-anonymous", "archive_sha256": _digest(archive),
            "audit": _summary(db),
        }, key)
        db.commit()
    return archive, checkpoint


def _path_binding(path, key):
    # Path is not exposed; receipt only binds this trusted local target path.
    return hmac.digest(key, b"synthetic-target-path-v1\0" + os.fsencode(path), "sha256").hex()


def _receipt(value, key):
    info = _open("recovery-receipt-v1", value, key)
    _fields(info, ("scope", "archive_sha256", "checkpoint_sha256", "target_binding", "start"))
    if info["scope"] != "new-fixture-segment" or info["start"] != 0:
        raise ValueError("Invalid recovery receipt")
    for field in ("archive_sha256", "checkpoint_sha256", "target_binding"):
        if not isinstance(info[field], str) or not _DIGEST.fullmatch(info[field]):
            raise ValueError("Invalid recovery receipt")
    return info


def restore_tenant(archive, checkpoint, *, expected_tenant, key, verifier, directory,
                   target, audit_limit=128):
    """Verify, build in a sibling temporary database, then publish without replacement."""
    boards = _archive(archive, expected_tenant, key)
    _source(checkpoint, archive, key)
    supplied = Path(target)
    target = supplied.parent.resolve() / supplied.name
    if os.path.lexists(target):
        raise FileExistsError("Synthetic restore target already exists")
    fd, staged_name = tempfile.mkstemp(prefix=".synthetic-recovery-", suffix=".sqlite", dir=target.parent)
    os.close(fd)
    staged = Path(staged_name)
    try:
        gateway = PersistentPilotGateway(verifier, directory, staged, boards=boards,
                                         audit_limit=audit_limit)
        with gateway._connection() as db:
            if (db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
                    or db.execute("PRAGMA foreign_key_check").fetchall()
                    or db.execute("SELECT count(*) FROM boards").fetchone()[0] != len(boards)
                    or _Boards(db).list_tenant(expected_tenant) != boards
                    or _summary(db)["high_water"] != 0):
                raise ValueError("Synthetic restore verification failed")
        receipt = _sign("recovery-receipt-v1", {
            "scope": "new-fixture-segment", "archive_sha256": _digest(archive),
            "checkpoint_sha256": _digest(checkpoint),
            "target_binding": _path_binding(target, key), "start": 0,
        }, key)
        # Hard-link publication is an atomic no-replace operation on supporting
        # local filesystems; if unsupported, fail closed rather than copy over.
        os.link(staged, target)
        gateway._database_path = target
        return gateway, receipt
    finally:
        staged.unlink(missing_ok=True)


def recovery_checkpoint(gateway, receipt, key):
    """Create a new-segment signed summary, linked to the trusted recovery receipt."""
    info = _receipt(receipt, key)
    if (not isinstance(gateway, PersistentPilotGateway)
            or info["target_binding"] != _path_binding(gateway._database_path, key)):
        raise ValueError("Recovery receipt is for a different target")
    with gateway._directory._lock, gateway._connection() as db:
        db.execute("BEGIN")
        audit = _summary(db)
        db.commit()
    return _sign("destination-checkpoint-v1", {"scope": "new-fixture-segment",
                 "receipt_sha256": _digest(receipt), "audit": audit}, key)


def verify_continuity(archive, source, receipt, destination, *, expected_tenant, key):
    """Verify signed lineage across independent audit segments, not historical replay."""
    _archive(archive, expected_tenant, key)
    old = _source(source, archive, key)
    recovery = _receipt(receipt, key)
    if (recovery["archive_sha256"] != _digest(archive)
            or recovery["checkpoint_sha256"] != _digest(source)):
        raise ValueError("Recovery receipt does not match source checkpoint")
    new = _open("destination-checkpoint-v1", destination, key)
    _fields(new, ("scope", "receipt_sha256", "audit"))
    if new["scope"] != "new-fixture-segment" or new["receipt_sha256"] != _digest(receipt):
        raise ValueError("Destination checkpoint does not match recovery receipt")
    _check_summary(new["audit"])
    return {"source_audit_scope": old["scope"], "source_high_water": old["audit"]["high_water"],
            "source_retained": old["audit"]["retained"], "destination_audit_scope": new["scope"],
            "destination_high_water": new["audit"]["high_water"],
            "destination_retained": new["audit"]["retained"]}
