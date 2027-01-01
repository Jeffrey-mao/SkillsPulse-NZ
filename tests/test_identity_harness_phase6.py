"""Synthetic, in-process only. Keys/tokens exist solely in test memory."""
from datetime import datetime, timezone
import unittest

try:
    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa
except ImportError as exc:
    raise unittest.SkipTest("Optional isolated identity test dependencies unavailable") from exc

from experiments.identity_harness import (
    AuthenticationDenied, AuthorizationDenied, IdentityVerifier,
    InMemoryDirectory, PilotGateway, PilotBoard,
)

ISSUER = "https://synthetic-issuer.invalid/"
AUDIENCE = "skillspulse-synthetic-pilot"
KID = "synthetic-key-1"
A = "test-org-a"
B = "test-org-b"


class IdentityHarnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.signing_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.untrusted_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        self.directory = InMemoryDirectory({
            (ISSUER, "owner", A): {"analyst"},
            (ISSUER, "other-owner", B): {"analyst"},
            (ISSUER, "viewer", A): {"viewer"},
            (ISSUER, "manager", A): {"manager"},
            (ISSUER, "admin", A): {"organization_admin"},
            (ISSUER, "owner", B): {"viewer"},  # same subject, different membership
            (ISSUER, "outsider", B): {"manager"},
            (ISSUER, "unshared", A): {"viewer"},
        })
        self.gateway = PilotGateway(
            IdentityVerifier(
                issuer=ISSUER, audience=AUDIENCE,
                key_id=KID, public_key=self.signing_key.public_key(),
            ),
            self.directory,
            (
                PilotBoard(A, "same-id", "owner", "Synthetic board A",
                           frozenset({"viewer", "manager"})),
                PilotBoard(B, "same-id", "other-owner", "Synthetic board B",
                           frozenset({"owner"})),
            ),
        )

    def token(self, sub="owner", *, key=None, headers=None, remove=(), **overrides):
        now = int(datetime.now(timezone.utc).timestamp())
        claims = {
            "iss": ISSUER, "aud": AUDIENCE, "sub": sub,
            "iat": now - 2, "nbf": now - 2, "exp": now + 300,
            "jti": "synthetic-test-jti", "client_id": "synthetic-client",
        }
        claims.update(overrides)
        for label in remove:
            claims.pop(label, None)
        header = {"typ": "at+jwt", "kid": KID}
        if headers:
            header.update(headers)
        return "Bearer " + jwt.encode(
            claims, key or self.signing_key, algorithm="RS256", headers=header
        )

    def deny(self, subject, action, tenant, board="same-id", **payload):
        with self.assertRaises(AuthorizationDenied):
            self.gateway.execute(self.token(subject), action, tenant, board, **payload)

    def test_owner_workflow_and_export(self):
        token = self.token()
        self.assertEqual(self.gateway.execute(token, "read_board", A, "same-id").title,
                         "Synthetic board A")
        self.gateway.execute(token, "create_board", A, "new-id", title="Draft")
        self.gateway.execute(token, "edit_board", A, "new-id", title="Revised")
        self.gateway.execute(token, "share_board", A, "new-id", share_subject="viewer")
        self.assertEqual(self.gateway.execute(self.token("viewer"), "read_board", A,
                                              "new-id").title, "Revised")
        self.assertEqual(self.gateway.execute(token, "export_board", A, "new-id")["title"],
                         "Revised")
        self.gateway.execute(token, "delete_board", A, "new-id")
        self.deny("owner", "read_board", A, "new-id")
        self.assertEqual([b.board_id for b in self.gateway.execute(token, "list_boards", A)],
                         ["same-id"])

    def test_tenant_and_direct_object_reference_even_with_same_id(self):
        token = self.token()
        self.assertEqual(self.gateway.execute(token, "read_board", A, "same-id").title,
                         "Synthetic board A")
        self.assertEqual(self.gateway.execute(token, "read_board", B, "same-id").title,
                         "Synthetic board B")
        self.deny("owner", "edit_board", B, title="intrusion")  # viewer there
        self.deny("owner", "export_board", B)
        self.deny("outsider", "read_board", A)
        self.deny("outsider", "share_board", A, share_subject="outsider")
        self.deny("owner", "share_board", A, share_subject="outsider")
        self.assertEqual(self.gateway.execute(self.token("other-owner"), "read_board", B,
                                              "same-id").title, "Synthetic board B")
        self.assertEqual(self.gateway.execute(token, "read_board", A, "same-id").title,
                         "Synthetic board A")

    def test_signed_client_role_and_tenant_claims_do_not_grant_authority(self):
        forged = self.token("viewer", organization=A, roles=["organization_admin", "manager"],
                            tenant=B, permissions=["edit_board", "manage_members"])
        with self.assertRaises(AuthorizationDenied):
            self.gateway.execute(forged, "edit_board", A, "same-id", title="no")
        with self.assertRaises(AuthorizationDenied):
            self.gateway.execute(forged, "list_members", A)
        with self.assertRaises(AuthorizationDenied):
            self.gateway.execute(forged, "read_board", B, "same-id")
        with self.assertRaises(AuthorizationDenied):
            self.gateway.execute(self.token("owner"), "create_board", A, "new",
                                 title="no", owner="admin")
        with self.assertRaises(AuthorizationDenied):
            self.gateway.execute(self.token("owner"), "create_board", A, "new",
                                 title="no", organization=B)

    def test_viewer_manager_admin_permissions_and_unshared(self):
        self.assertEqual(self.gateway.execute(self.token("viewer"), "read_board", A,
                                              "same-id").title, "Synthetic board A")
        self.deny("viewer", "export_board", A)
        self.deny("viewer", "edit_board", A, title="x")
        self.deny("viewer", "share_board", A, share_subject="unshared")
        self.deny("viewer", "delete_board", A)
        self.deny("viewer", "create_board", A, "new", title="x")
        self.assertEqual(self.gateway.execute(self.token("manager"), "export_board", A,
                                              "same-id")["title"], "Synthetic board A")
        self.deny("manager", "edit_board", A, title="x")
        self.deny("manager", "share_board", A, share_subject="unshared")
        self.deny("unshared", "read_board", A)
        self.assertEqual(self.gateway.execute(self.token("unshared"), "list_boards", A), ())
        self.deny("admin", "read_board", A)
        self.deny("admin", "export_board", A)
        self.deny("admin", "create_board", A, "new", title="x")
        self.assertEqual(self.gateway.execute(self.token("admin"), "list_members", A),
                         ("admin", "manager", "owner", "unshared", "viewer"))
        self.deny("admin", "list_members", B, board=None)
        self.deny("owner", "list_members", A, board=None)
        self.deny("owner", "unknown_action", A)

    def test_membership_revoke_and_downgrade_same_signed_token(self):
        viewer_token = self.token("viewer")
        owner_token = self.token("owner")
        self.gateway.execute(viewer_token, "read_board", A, "same-id")
        self.directory.revoke(ISSUER, "viewer", A)
        with self.assertRaises(AuthorizationDenied):
            self.gateway.execute(viewer_token, "read_board", A, "same-id")
        self.directory.set_roles(ISSUER, "owner", A, {"viewer"})
        with self.assertRaises(AuthorizationDenied):
            self.gateway.execute(owner_token, "edit_board", A, "same-id", title="no")
        self.assertEqual(self.gateway.execute(owner_token, "read_board", A,
                                              "same-id").title, "Synthetic board A")
        self.assertEqual(self.gateway.execute(owner_token, "read_board", B,
                                              "same-id").title, "Synthetic board B")
        self.directory.revoke(ISSUER, "owner", A)
        with self.assertRaises(AuthorizationDenied):
            self.gateway.execute(owner_token, "list_boards", A)

    def test_invalid_token_fails_before_operations(self):
        now = int(datetime.now(timezone.utc).timestamp())
        valid = self.token()
        raw = valid.removeprefix("Bearer ")
        head, body, signature = raw.split(".")
        tampered_signature = ("A" if signature[0] != "A" else "B") + signature[1:]
        bad = {
            "missing": None,
            "malformed": "Bearer not.a.jwt",
            "untrusted_key": self.token(key=self.untrusted_key),
            "expired": self.token(iat=now - 30, nbf=now - 30, exp=now - 1),
            "future": self.token(iat=now + 100, nbf=now + 100, exp=now + 300),
            "wrong_aud": self.token(aud="wrong-api"),
            "multiple_aud": self.token(aud=[AUDIENCE, "other-api"]),
            "wrong_issuer": self.token(iss="https://other.invalid/"),
            "missing_sub": self.token(remove=("sub",)),
            "missing_aud": self.token(remove=("aud",)),
            "missing_issuer": self.token(remove=("iss",)),
            "missing_jti": self.token(remove=("jti",)),
            "missing_client": self.token(remove=("client_id",)),
            "numeric_sub": self.token(sub=7),
            "string_time": self.token(exp=str(now + 300)),
            "missing_exp": self.token(remove=("exp",)),
            "missing_iat": self.token(remove=("iat",)),
            "missing_nbf": self.token(remove=("nbf",)),
            "empty_sub": self.token(sub=""),
            "bad_type": self.token(headers={"typ": "JWT"}),
            "bad_kid": self.token(headers={"kid": "other-key"}),
            "bad_critical_header": self.token(headers={"crit": ["custom"], "custom": True}),
            "untrusted_key_url": self.token(headers={"jku": "https://bad.invalid/"}),
            "tampered": "Bearer " + ".".join((head, body, tampered_signature)),
            "no_bearer": raw,
            "oversize": "Bearer " + ("x" * 9000),
            "too_long_lifetime": self.token(exp=now + 5000),
        }
        for label, auth in bad.items():
            with self.subTest(label=label), self.assertRaises(AuthenticationDenied):
                self.gateway.execute(auth, "edit_board", A, "same-id", title="never")
        with self.assertRaises(AuthorizationDenied):
            self.gateway.execute(self.token("unknown"), "read_board", A, "same-id")
        self.assertEqual(self.gateway.execute(valid, "read_board", A, "same-id").title,
                         "Synthetic board A")

    def test_uniform_direct_object_denial_and_revoked_share_target(self):
        messages = []
        for target in ("same-id", "missing-id"):
            with self.assertRaises(AuthorizationDenied) as raised:
                self.gateway.execute(self.token("unshared"), "read_board", A, target)
            messages.append(str(raised.exception))
        self.assertEqual(messages[0], messages[1])
        self.directory.revoke(ISSUER, "viewer", A)
        self.deny("owner", "share_board", A, share_subject="viewer")
        with self.assertRaises(AuthorizationDenied):
            self.gateway.execute(self.token("viewer"), "read_board", A, "same-id")
        self.deny("owner", "create_board", A, "same-id", title="overwrite")
        self.assertEqual(self.gateway.execute(self.token(), "read_board", A,
                                              "same-id").title, "Synthetic board A")
        visible = self.gateway.execute(self.token("manager"), "read_board", A, "same-id")
        self.assertFalse(hasattr(visible, "shared_subjects"))
        exported = self.gateway.execute(self.token("manager"), "export_board", A, "same-id")
        self.assertEqual(set(exported), {"organization", "board_id", "title"})

    def test_reject_unsigned_wrong_alg_and_untrusted_keys(self):
        now = int(datetime.now(timezone.utc).timestamp())
        claims = {"iss": ISSUER, "aud": AUDIENCE, "sub": "owner", "iat": now,
                  "exp": now + 100, "nbf": now, "jti": "synthetic-test",
                  "client_id": "synthetic-client"}
        for algorithm, key in (("none", None), ("HS256", b"x" * 32)):
            with self.subTest(algorithm=algorithm), self.assertRaises(AuthenticationDenied):
                item = jwt.encode(claims, key, algorithm=algorithm,
                                  headers={"typ": "at+jwt", "kid": KID})
                self.gateway.execute("Bearer " + item, "read_board", A, "same-id")


if __name__ == "__main__":
    unittest.main()
