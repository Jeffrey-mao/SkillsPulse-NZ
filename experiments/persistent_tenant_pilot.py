"""SQLite-backed synthetic gateway. No desktop import, CLI, or network entrypoint.

The trusted fixture supplies its own verifier, membership directory and disposable
database path; no request controls them. Reuses Phase6's authorization operations.
"""
from contextlib import contextmanager
from pathlib import Path
import sqlite3

from experiments.identity_harness import (
    AuthenticationDenied, AuthorizationDenied, PilotBoard, PilotGateway,
)

_SCHEMA = (
    """CREATE TABLE boards (
           organization TEXT NOT NULL, board_id TEXT NOT NULL, owner TEXT NOT NULL,
           title TEXT NOT NULL, PRIMARY KEY (organization, board_id))""",
    """CREATE TABLE board_shares (
           organization TEXT NOT NULL, board_id TEXT NOT NULL, subject TEXT NOT NULL,
           PRIMARY KEY (organization, board_id, subject),
           FOREIGN KEY (organization, board_id) REFERENCES boards(organization, board_id)
           ON DELETE CASCADE)""",
    """CREATE TABLE audit_events (
           sequence INTEGER PRIMARY KEY AUTOINCREMENT,
           action TEXT NOT NULL CHECK(action IN ('list_members','list_boards','read_board',
               'export_board','create_board','edit_board','share_board','delete_board','unknown')),
           outcome TEXT NOT NULL CHECK(outcome IN ('allowed','authentication_denied',
               'authorization_denied')))""",
)
_TABLES = {"boards", "board_shares", "audit_events", "sqlite_sequence"}
_ACTIONS = frozenset({"list_members", "list_boards", *PilotGateway._BOARD_ACTIONS})


class _Boards:
    """A transaction-scoped implementation of the base gateway's narrow storage API."""

    def __init__(self, db):
        self.db = db

    def _board(self, row):
        if row is None:
            return None
        org, board_id, owner, title = row
        shares = self.db.execute(
            "SELECT subject FROM board_shares WHERE organization=? AND board_id=?",
            (org, board_id),
        )
        return PilotBoard(org, board_id, owner, title, frozenset(x[0] for x in shares))

    def get(self, key):
        return self._board(self.db.execute(
            "SELECT organization,board_id,owner,title FROM boards WHERE organization=? AND board_id=?",
            key,
        ).fetchone())

    def list_tenant(self, tenant):
        rows = self.db.execute(
            "SELECT organization,board_id,owner,title FROM boards WHERE organization=? ORDER BY board_id",
            (tenant,),
        )
        return tuple(self._board(row) for row in rows)

    def __setitem__(self, key, board):
        if key != (board.organization, board.board_id):
            raise ValueError("Invalid synthetic storage key")
        self.db.execute(
            "INSERT INTO boards(organization,board_id,owner,title) VALUES (?,?,?,?) "
            "ON CONFLICT(organization,board_id) DO UPDATE SET title=excluded.title",
            (*key, board.owner, board.title),
        )
        self.db.execute("DELETE FROM board_shares WHERE organization=? AND board_id=?", key)
        self.db.executemany(
            "INSERT INTO board_shares(organization,board_id,subject) VALUES (?,?,?)",
            [(*key, subject) for subject in sorted(board.shared_subjects)],
        )

    def __delitem__(self, key):
        self.db.execute("DELETE FROM boards WHERE organization=? AND board_id=?", key)


class PersistentPilotGateway(PilotGateway):
    """Disposable single-process synthetic SQLite store with transactional audit.

    Membership stays independently provisioned in memory and must be provided after
    restart. A board's data and sharing ACL persist, but a stored ACL grants nothing
    to a subject whose current membership is absent.
    """

    def __init__(self, verifier, directory, database_path, *, boards=(), audit_limit=128):
        super().__init__(verifier, directory)
        if type(audit_limit) is not int or not 1 <= audit_limit <= 1024:
            raise ValueError("Invalid synthetic audit limit")
        # The caller is trusted; there is deliberately no path/name from HTTP.
        self._database_path = Path(database_path).resolve()
        self._audit_limit = audit_limit
        seeds = tuple(boards)
        keys = set()
        for board in seeds:
            if not isinstance(board, PilotBoard) or (board.organization, board.board_id) in keys:
                raise ValueError("Invalid synthetic board fixture")
            keys.add((board.organization, board.board_id))
        with self._connection(create=True) as db:
            db.execute("BEGIN IMMEDIATE")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            tables = {x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if version == 0 and not tables:
                for statement in _SCHEMA:
                    db.execute(statement)
                store = _Boards(db)
                for board in seeds:
                    store[board.organization, board.board_id] = board
                db.execute("PRAGMA user_version=1")
            elif version != 1 or tables != _TABLES:
                raise ValueError("Unsupported synthetic database schema")
            elif seeds:
                raise ValueError("Cannot reseed an existing synthetic database")
            self._prune(db)
            db.commit()

    @contextmanager
    def _connection(self, *, create=False):
        mode = "rwc" if create else "rw"
        db = sqlite3.connect(f"{self._database_path.as_uri()}?mode={mode}", uri=True,
                             timeout=0.25, isolation_level=None)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            yield db
        finally:
            # On errors, roll back any uncommitted changes before closing.
            if db.in_transaction:
                db.rollback()
            db.close()

    def _prune(self, db):
        db.execute(
            "DELETE FROM audit_events WHERE sequence NOT IN "
            "(SELECT sequence FROM audit_events ORDER BY sequence DESC LIMIT ?)",
            (self._audit_limit,),
        )

    def _record(self, db, action, outcome):
        normalized = action if isinstance(action, str) and action in _ACTIONS else "unknown"
        db.execute("INSERT INTO audit_events(action,outcome) VALUES (?,?)", (normalized, outcome))
        self._prune(db)

    def _tenant_boards(self, tenant):
        return self._boards.list_tenant(tenant)

    def execute(self, authorization, action, tenant, board_id=None, **payload):
        # Hold the same directory lock as the original gateway for the complete
        # transaction, including membership check, board/ACL update and audit.
        # Separate listeners with this gateway serialize on that same lock.
        with self._directory._lock, self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            self._boards = _Boards(db)
            try:
                db.execute("SAVEPOINT operation")
                denied = None
                try:
                    result = super().execute(authorization, action, tenant, board_id, **payload)
                except (AuthenticationDenied, AuthorizationDenied) as exc:
                    db.execute("ROLLBACK TO operation")
                    denied = exc
                db.execute("RELEASE operation")
                outcome = ("authentication_denied" if isinstance(denied, AuthenticationDenied)
                           else "authorization_denied" if denied else "allowed")
                self._record(db, action, outcome)
                db.commit()
                if denied is not None:
                    raise denied
                return result
            finally:
                # Never retain a closed DB handle or a mutable board cache.
                self._boards = {}

    def audit_snapshot(self):
        """Trusted test-process inspection only. No API endpoint or payloads."""
        with self._directory._lock, self._connection() as db:
            return tuple({"sequence": seq, "action": action, "outcome": outcome}
                         for seq, action, outcome in db.execute(
                             "SELECT sequence,action,outcome FROM audit_events ORDER BY sequence"))
