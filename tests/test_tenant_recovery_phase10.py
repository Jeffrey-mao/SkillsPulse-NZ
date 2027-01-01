"""Actual HTTP backup/recovery evaluation using only synthetic test fixtures."""
import json
import secrets
import sqlite3
from unittest import mock

from tests import test_persistent_tenant_phase9 as base
from experiments.identity_harness import InMemoryDirectory
from experiments.persistent_tenant_pilot import PersistentPilotGateway
from experiments.tenant_recovery_pilot import (
    backup_tenant, restore_tenant, verify_continuity, recovery_checkpoint,
    _open, _sign, _digest,
)

A, B, ISSUER = base.A, base.B, base.ISSUER


class RecoveryTests(base.PersistentHTTPTests):
    def backup(self):
        key = secrets.token_bytes(32)
        archive, checkpoint = backup_tenant(self.fixture, A, key)
        return key, archive, checkpoint

    def recover(self, key, archive, checkpoint):
        target = self.db.with_name("recovered.sqlite")
        directory = InMemoryDirectory({
            (ISSUER, "owner", A): {"analyst"},
            (ISSUER, "viewer", A): {"viewer"},
            (ISSUER, "outsider", B): {"manager"},
            (ISSUER, "other-owner", B): {"analyst"},
        })
        return restore_tenant(archive, checkpoint, expected_tenant=A, key=key,
                              verifier=self.verifier, directory=directory,
                              target=target, audit_limit=8), target

    def test_backup_restore_http_and_checkpoint_chain(self):
        path = self.path(A, "extra")
        self.expect(201, "POST", path, token=self.token(), body={"title": "Synthetic recover me"})
        self.expect(200, "POST", path + "/share", token=self.token(), body={"share_subject": "viewer"})
        self.expect(200, "GET", self.path(B, "same-id"), token=self.token("other-owner"))
        key, archive, checkpoint = self.backup()
        self.assertNotIn(b"Synthetic B", archive)
        self.assertNotIn(B.encode(), archive)
        self.assertNotIn(b"other-owner", archive)
        self.assertNotIn(self.token().encode(), archive)
        self.assertNotIn(key, archive + checkpoint)
        self.assertNotIn(b"read_board", checkpoint)
        self.assertNotIn(A.encode(), checkpoint)
        (restored, receipt), target = self.recover(key, archive, checkpoint)
        self.assertEqual(restored.audit_snapshot(), ())
        with self.assertRaises(ValueError):
            recovery_checkpoint(self.fixture, receipt, key)
        self.assert_original()
        self.stop()
        self.fixture = restored
        self.directory = restored._directory
        self.db = target
        self.start()
        value, _ = self.expect(200, "GET", path, token=self.token("viewer"))
        self.assertEqual(value["data"]["title"], "Synthetic recover me")
        self.expect(403, "PATCH", path, token=self.token("viewer"), body={"title": "no"})
        self.expect(403, "GET", self.path(B, "same-id"), token=self.token("other-owner"))
        self.directory.revoke(ISSUER, "viewer", A)
        self.expect(403, "GET", path, token=self.token("viewer"))
        self.reopen()
        self.expect(200, "GET", path, token=self.token())
        destination = recovery_checkpoint(self.fixture, receipt, key)
        verified = verify_continuity(archive, checkpoint, receipt, destination, expected_tenant=A, key=key)
        self.assertEqual(verified["source_audit_scope"], "fixture-global-anonymous")
        self.assertEqual(verified["destination_audit_scope"], "new-fixture-segment")
        self.assertEqual(verified["source_high_water"], 3)
        self.assertEqual(verified["destination_high_water"], 5)
        self.assertEqual(verified["source_retained"], 3)
        self.assertEqual(verified["destination_retained"], 5)
        self.expect(404, "GET", "/backup", token=self.token())
        self.expect(404, "POST", "/restore", token=self.token(), body={"title": "no"})
        self.assertNotIn(b"read_board", destination)
        for invalid_receipt, invalid_destination in ((receipt[:-1] + b"!", destination),
                                                     (receipt, destination[:-1] + b"!")):
            with self.assertRaises(ValueError):
                verify_continuity(archive, checkpoint, invalid_receipt, invalid_destination,
                                  expected_tenant=A, key=key)

    def test_tampered_wrong_tenant_key_checkpoint_and_existing_target(self):
        key, archive, checkpoint = self.backup()
        target = self.db.with_name("recovered.sqlite")
        args = dict(expected_tenant=A, key=key, verifier=self.verifier,
                    directory=self.directory, target=target)
        for content, check, override in (
            (archive[:-1] + b"!", checkpoint, {}),
            (archive, checkpoint[:-1] + b"!", {}),
            (archive, checkpoint, {"expected_tenant": B}),
            (archive, checkpoint, {"key": secrets.token_bytes(32)}),
        ):
            with self.subTest(override=str(set(override))):
                with self.assertRaises(ValueError):
                    restore_tenant(content, check, **(args | override))
                self.assertFalse(target.exists())
        self.expect(200, "GET", self.path(), token=self.token())
        _, unrelated = backup_tenant(self.fixture, A, key)
        with self.assertRaises(ValueError):
            restore_tenant(archive, unrelated, **args)
        target.write_bytes(b"do not replace")
        with self.assertRaises(FileExistsError):
            restore_tenant(archive, checkpoint, **args)
        self.assertEqual(target.read_bytes(), b"do not replace")

    def test_even_signed_mixed_tenant_or_duplicate_archive_is_rejected(self):
        key, archive, checkpoint = self.backup()
        content = _open("tenant-archive-v1", archive, key)
        source = _open("source-checkpoint-v1", checkpoint, key)
        target = self.db.with_name("recovered.sqlite")
        payloads = [
            content | {"boards": [content["boards"][0] | {"organization": B}]},
            content | {"boards": [content["boards"][0], content["boards"][0]]},
            content | {"boards": [content["boards"][0] | {"shared_subjects": ["viewer", "viewer"]}]},
        ]
        for payload in payloads:
            forged = _sign("tenant-archive-v1", payload, key)
            linked = _sign("source-checkpoint-v1", source | {"archive_sha256": _digest(forged)}, key)
            with self.assertRaises(ValueError):
                restore_tenant(forged, linked, expected_tenant=A, key=key, verifier=self.verifier,
                               directory=self.directory, target=target)
            self.assertFalse(target.exists())
        self.assert_original()

    def test_injected_restore_transaction_failure_preserves_source_and_no_target(self):
        self.expect(201, "POST", self.path(A, "extra"), token=self.token(), body={"title": "Second"})
        key, archive, checkpoint = self.backup()
        target = self.db.with_name("recovered.sqlite")
        from experiments import persistent_tenant_pilot as storage
        original = storage._Boards.__setitem__
        def fault(store, key, board):
            if board.board_id == "same-id":
                raise sqlite3.OperationalError("synthetic fault")
            return original(store, key, board)
        with mock.patch.object(storage._Boards, "__setitem__", fault):
            with self.assertRaises(sqlite3.OperationalError):
                self.recover(key, archive, checkpoint)
        self.assertFalse(target.exists())
        self.assertEqual(sorted(x.name for x in target.parent.iterdir()), [self.db.name])
        self.assert_original()
        self.recover(key, archive, checkpoint)
        self.assertTrue(target.exists())


if __name__ == "__main__":
    import unittest
    unittest.main()
