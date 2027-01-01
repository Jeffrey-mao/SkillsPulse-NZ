"""HTTP and restart tests for the isolated synthetic persistent pilot."""
import sqlite3
import tempfile
from pathlib import Path
import unittest

from tests import test_tenant_http_pilot_phase7 as base
from experiments.identity_harness import IdentityVerifier, InMemoryDirectory, PilotBoard
from experiments.persistent_tenant_pilot import PersistentPilotGateway
from experiments.tenant_http_pilot import running_pilot

A, B, ISSUER = base.A, base.B, base.ISSUER


class PersistentHTTPTests(base.TenantHTTPTests):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "synthetic.sqlite"
        self.directory = InMemoryDirectory({
            (ISSUER, "owner", A): {"analyst"},
            (ISSUER, "owner", B): {"viewer"},
            (ISSUER, "other-owner", B): {"analyst"},
            (ISSUER, "viewer", A): {"viewer"},
            (ISSUER, "manager", A): {"manager"},
            (ISSUER, "admin", A): {"organization_admin"},
            (ISSUER, "unshared", A): {"viewer"},
            (ISSUER, "outsider", B): {"manager"},
        })
        self.verifier = IdentityVerifier(issuer=ISSUER, audience=base.AUDIENCE, key_id=base.KID,
                                        public_key=self.signer.public_key())
        self.fixture = PersistentPilotGateway(
            self.verifier, self.directory, self.db,
            boards=(PilotBoard(A, "same-id", "owner", "Synthetic A", frozenset({"viewer", "manager"})),
                    PilotBoard(B, "same-id", "other-owner", "Synthetic B", frozenset({"owner"}))),
            audit_limit=8,
        )
        self.start()
        self.addCleanup(self.stop)

    def start(self):
        self.pilot = running_pilot(self.fixture)
        self.host, self.port = self.pilot.__enter__()

    def stop(self):
        if self.pilot:
            self.pilot.__exit__(None, None, None)
            self.pilot = None

    def reopen(self):
        self.stop()
        self.fixture = PersistentPilotGateway(self.verifier, self.directory, self.db, audit_limit=8)
        self.start()

    def test_full_http_restart_with_scoped_ids_and_persistent_acl(self):
        owner = self.token()
        path = self.path(A, "duplicate")
        self.expect(201, "POST", path, token=owner, body={"title": "Synthetic 'quoted'; SQL-looking"})
        self.expect(201, "POST", self.path(B, "duplicate"), token=self.token("other-owner"),
                    body={"title": "Different organization"})
        self.expect(200, "POST", path + "/share", token=owner, body={"share_subject": "viewer"})
        self.expect(200, "DELETE", self.path(A, "same-id"), token=owner)
        with sqlite3.connect(self.db) as db:
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(db.execute("SELECT subject FROM board_shares WHERE organization=? AND board_id=?",
                                        (A, "same-id")).fetchall(), [])
        self.reopen()
        item, _ = self.expect(200, "GET", path, token=self.token("viewer"))
        self.assertEqual(item["data"]["title"], "Synthetic 'quoted'; SQL-looking")
        self.expect(403, "GET", self.path(B, "duplicate"), token=self.token("viewer"))
        item, _ = self.expect(200, "GET", self.path(B, "duplicate"), token=self.token("other-owner"))
        self.assertEqual(item["data"]["title"], "Different organization")
        self.expect(403, "GET", self.path(A, "same-id"), token=owner)
        self.directory.revoke(ISSUER, "viewer", A)
        self.expect(403, "GET", path, token=self.token("viewer"))
        self.expect(200, "PATCH", path, token=owner, body={"title": "Reopened"})
        self.reopen()
        item, _ = self.expect(200, "GET", path, token=owner)
        self.assertEqual(item["data"]["title"], "Reopened")

    def test_redacted_bounded_audit_persists_no_http_access(self):
        owner = self.token()
        forbidden = "Synthetic-private-title-not-for-audit"
        self.expect(200, "PATCH", self.path(A, "same-id"), token=owner, body={"title": forbidden})
        self.expect(401, "GET", self.path(), token="Bearer invalid-secret-fixture")
        self.expect(403, "GET", self.path(B, "same-id"), token=self.token("viewer"))
        audit = self.fixture.audit_snapshot()
        self.assertEqual([(row["action"], row["outcome"]) for row in audit],
                         [("edit_board", "allowed"), ("list_boards", "authentication_denied"),
                          ("read_board", "authorization_denied")])
        for row in audit:
            self.assertEqual(set(row), {"sequence", "action", "outcome"})
        for text in (forbidden, owner, A, B, "same-id", "owner", "invalid-secret-fixture"):
            self.assertNotIn(text, str(audit))
        self.expect(404, "GET", "/audit", token=owner)
        for _ in range(10):
            self.expect(200, "GET", self.path(), token=owner)
        before = self.fixture.audit_snapshot()
        self.assertEqual(len(before), 8)
        self.assertTrue(all(x["action"] == "list_boards" for x in before))
        self.reopen()
        self.assertEqual(self.fixture.audit_snapshot(), before)

    def test_atomic_mutation_audit_failure_and_locked_database(self):
        path = self.path(A, "same-id")
        with sqlite3.connect(self.db) as db:
            db.execute("""CREATE TRIGGER synthetic_fault BEFORE INSERT ON audit_events
                        BEGIN SELECT RAISE(ABORT, 'synthetic-private-fault'); END""")
        error, _ = self.expect(500, "PATCH", path, token=self.token(), body={"title": "Should roll back"})
        self.assertEqual(error, {"error": "Operation unavailable"})
        with sqlite3.connect(self.db) as db:
            db.execute("DROP TRIGGER synthetic_fault")
        self.assert_original()
        with sqlite3.connect(self.db, isolation_level=None) as lock:
            lock.execute("BEGIN IMMEDIATE")
            self.expect(500, "PATCH", path, token=self.token(), body={"title": "Busy rollback"})
            lock.execute("ROLLBACK")
        self.assert_original()
        self.expect(200, "PATCH", path, token=self.token(), body={"title": "Recovered"})
        self.reopen()
        item, _ = self.expect(200, "GET", path, token=self.token())
        self.assertEqual(item["data"]["title"], "Recovered")

    def test_missing_database_is_not_silently_reinitialized_by_http(self):
        moved = self.db.with_suffix(".held")
        self.db.rename(moved)
        try:
            result, _ = self.expect(500, "GET", self.path(), token=self.token())
            self.assertEqual(result, {"error": "Operation unavailable"})
            self.assertFalse(self.db.exists())
        finally:
            moved.rename(self.db)
        self.assert_original()

    def test_reject_unknown_schema_and_reseed(self):
        with self.assertRaises(ValueError):
            PersistentPilotGateway(self.verifier, self.directory, self.db,
                                   boards=(PilotBoard(A, "new", "owner", "No reseed"),))
        incompatible = Path(self.tmp.name) / "incompatible.sqlite"
        with sqlite3.connect(incompatible) as db:
            db.execute("CREATE TABLE unrelated (value TEXT)")
        with self.assertRaises(ValueError):
            PersistentPilotGateway(self.verifier, self.directory, incompatible)
        with sqlite3.connect(incompatible) as db:
            self.assertEqual(db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall(),
                             [("unrelated",)])
