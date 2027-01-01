"""Actual loopback HTTP evaluation with synthetic identities, no real account data."""
import http.client
import io
import json
import socket
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone

try:
    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa
except ImportError as exc:
    raise unittest.SkipTest("Optional identity/HTTP pilot dependencies unavailable") from exc

from experiments.identity_harness import IdentityVerifier, InMemoryDirectory, PilotBoard, PilotGateway
from experiments.tenant_http_pilot import running_pilot, MAX_BODY_BYTES

ISSUER = "https://synthetic-issuer.invalid/"
AUDIENCE = "skillspulse-synthetic-pilot"
KID = "synthetic-rsa-1"
A = "test-org-a"
B = "test-org-b"


class TenantHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.signer = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.untrusted = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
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
        self.fixture = PilotGateway(
            IdentityVerifier(issuer=ISSUER, audience=AUDIENCE, key_id=KID,
                             public_key=self.signer.public_key()),
            self.directory,
            (PilotBoard(A, "same-id", "owner", "Synthetic A", frozenset({"viewer", "manager"})),
             PilotBoard(B, "same-id", "other-owner", "Synthetic B", frozenset({"owner"}))),
        )
        self.pilot = running_pilot(self.fixture)
        self.host, self.port = self.pilot.__enter__()
        self.addCleanup(self.pilot.__exit__, None, None, None)

    def token(self, sub="owner", *, key=None, headers=None, **claims):
        now = int(datetime.now(timezone.utc).timestamp())
        values = dict(iss=ISSUER, aud=AUDIENCE, sub=sub, exp=now + 300, iat=now - 2,
                      nbf=now - 2, jti="synthetic-jti", client_id="synthetic-client")
        values.update(claims)
        header = {"kid": KID, "typ": "at+jwt"}
        header.update(headers or {})
        return "Bearer " + jwt.encode(values, key or self.signer, algorithm="RS256", headers=header)

    def path(self, tenant=A, board=None, suffix=None):
        path = f"/v1/tenants/{tenant}/boards"
        if board: path += f"/{board}"
        if suffix: path += f"/{suffix}"
        return path

    def request(self, method, path, *, token=None, body=None, extra=None, raw=None):
        headers = {"Authorization": token} if token is not None else {}
        headers.update(extra or {})
        if body is not None:
            raw = json.dumps(body).encode("utf-8")
            headers.setdefault("Content-Type", "application/json")
        connection = http.client.HTTPConnection(self.host, self.port, timeout=4)
        try:
            connection.request(method, path, body=raw, headers=headers)
            response = connection.getresponse()
            payload = response.read()
            data = json.loads(payload) if payload else None
            return response.status, data, dict(response.getheaders())
        finally:
            connection.close()

    def expect(self, code, method, path, **kw):
        status, result, headers = self.request(method, path, **kw)
        self.assertEqual(status, code, (method, path, result))
        self.assertEqual(headers.get("Cache-Control"), "no-store")
        self.assertEqual(headers.get("Connection"), "close")
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(headers.get("Content-Type"), "application/json; charset=utf-8")
        self.assertNotIn("Access-Control-Allow-Origin", headers)
        if code >= 400:
            self.assertEqual(set(result), {"error"})
            if kw.get("token"):
                self.assertNotIn(kw["token"], json.dumps(result))
        return result, headers

    def assert_original(self):
        result, _ = self.expect(200, "GET", self.path(A, "same-id"), token=self.token())
        self.assertEqual(result["data"]["title"], "Synthetic A")

    def test_actual_http_owner_lifecycle_and_export(self):
        self.assertEqual(self.host, "127.0.0.1")
        self.assertTrue(0 < self.port <= 65535)
        owner = self.token()
        path = self.path(A, "new-board")
        item, _ = self.expect(201, "POST", path, token=owner, body={"title": "Public fixture"})
        self.assertEqual(item["data"], {"organization": A, "board_id": "new-board", "title": "Public fixture"})
        self.expect(200, "PATCH", path, token=owner, body={"title": "Updated"})
        self.expect(200, "POST", path + "/share", token=owner, body={"share_subject": "viewer"})
        visible, _ = self.expect(200, "GET", path, token=self.token("viewer"))
        self.assertEqual(visible["data"]["title"], "Updated")
        self.assertEqual(set(visible["data"]), {"organization", "board_id", "title"})
        exported, _ = self.expect(200, "GET", path + "/export", token=owner)
        self.assertEqual(exported, visible)
        listed, _ = self.expect(200, "GET", self.path(), token=owner)
        self.assertEqual({x["board_id"] for x in listed["data"]}, {"same-id", "new-board"})
        deleted, _ = self.expect(200, "DELETE", path, token=owner)
        self.assertEqual(deleted, {"data": {"deleted": True}})
        self.expect(403, "GET", path, token=owner)

    def test_actual_http_cross_tenant_direct_object_and_uniform_denial(self):
        owner = self.token()
        a, _ = self.expect(200, "GET", self.path(A, "same-id"), token=owner)
        b, _ = self.expect(200, "GET", self.path(B, "same-id"), token=owner)
        self.assertEqual(a["data"]["title"], "Synthetic A")
        self.assertEqual(b["data"]["title"], "Synthetic B")
        self.expect(403, "PATCH", self.path(B, "same-id"), token=owner, body={"title": "intrusion"})
        self.expect(403, "GET", self.path(B, "same-id", "export"), token=owner)
        self.expect(403, "POST", self.path(A, "same-id", "share"), token=owner,
                    body={"share_subject": "outsider"})
        denials = [self.expect(403, "GET", self.path(A, x), token=self.token("unshared"))[0]
                   for x in ("same-id", "missing-id")]
        self.assertEqual(*denials)
        self.expect(403, "GET", self.path(A, "same-id"), token=self.token("outsider"))
        self.expect(403, "POST", self.path(A, "same-id"), token=owner, body={"title": "override"})
        self.assert_original()
        other, _ = self.expect(200, "GET", self.path(B, "same-id"), token=self.token("other-owner"))
        self.assertEqual(other["data"]["title"], "Synthetic B")

    def test_actual_http_roles_and_member_admin_separation(self):
        target = self.path(A, "same-id")
        viewer = self.token("viewer")
        self.expect(200, "GET", target, token=viewer)
        for method, path, body in (("GET", target + "/export", None), ("PATCH", target, {"title": "x"}),
                                   ("POST", target + "/share", {"share_subject": "unshared"}),
                                   ("DELETE", target, None), ("POST", self.path(A, "new"), {"title": "x"})):
            with self.subTest(method=method, path=path):
                self.expect(403, method, path, token=viewer, body=body)
        self.expect(200, "GET", target + "/export", token=self.token("manager"))
        self.expect(403, "PATCH", target, token=self.token("manager"), body={"title": "x"})
        listing, _ = self.expect(200, "GET", self.path(), token=self.token("unshared"))
        self.assertEqual(listing, {"data": []})
        admin = self.token("admin")
        self.expect(403, "GET", target, token=admin)
        self.expect(403, "GET", self.path(), token=admin)
        members, _ = self.expect(200, "GET", f"/v1/tenants/{A}/members", token=admin)
        self.assertEqual(set(members["data"]), {"owner", "viewer", "manager", "admin", "unshared"})
        self.expect(403, "GET", f"/v1/tenants/{B}/members", token=admin)
        self.expect(403, "GET", f"/v1/tenants/{A}/members", token=self.token())
        self.assert_original()

    def test_signed_forged_roles_and_untrusted_client_metadata(self):
        forged = self.token("viewer", tenant=B, roles=["organization_admin", "manager"])
        target = self.path(A, "same-id")
        self.expect(403, "PATCH", target, token=forged, body={"title": "x"})
        self.expect(403, "GET", self.path(B, "same-id"), token=forged)
        self.expect(403, "GET", f"/v1/tenants/{A}/members", token=forged)
        self.expect(400, "PATCH", target, token=self.token(), body={"title": "x", "owner": "admin"})
        self.expect(400, "POST", self.path(A, "new"), token=self.token(), body={"title": "x", "organization": B})
        self.expect(400, "PATCH", target, token=forged, body={"title": "x"}, extra={"X-Role": "manager"})
        self.assert_original()

    def test_revocation_and_downgrade_apply_to_same_bearer_on_next_http_request(self):
        viewer, owner = self.token("viewer"), self.token()
        target = self.path(A, "same-id")
        self.expect(200, "GET", target, token=viewer)
        self.directory.revoke(ISSUER, "viewer", A)
        self.expect(403, "GET", target, token=viewer)
        self.expect(403, "POST", target + "/share", token=owner, body={"share_subject": "viewer"})
        self.directory.set_roles(ISSUER, "owner", A, {"viewer"})
        self.expect(403, "PATCH", target, token=owner, body={"title": "intrusion"})
        self.expect(403, "GET", target + "/export", token=owner)
        self.expect(200, "GET", target, token=owner)
        self.directory.revoke(ISSUER, "owner", A)
        self.expect(403, "GET", target, token=owner)
        self.expect(200, "GET", self.path(B, "same-id"), token=owner)

    def test_actual_authentication_denials_and_no_token_issue_endpoint(self):
        now = int(datetime.now(timezone.utc).timestamp())
        token = self.token()
        head, body, tail = token.removeprefix("Bearer ").split(".")
        tampered = "Bearer " + ".".join((head, body, ("A" if tail[0] != "A" else "B") + tail[1:]))
        bad = [None, "Bearer malformed", self.token(key=self.untrusted), tampered,
               self.token(aud="bad"), self.token(iss="https://other.invalid/"),
               self.token(iat=now - 100, nbf=now - 100, exp=now - 10),
               self.token(iat=now + 60, nbf=now + 60), self.token(headers={"typ": "JWT"}),
               self.token(headers={"kid": "other"}), self.token(roles=["admin"], sub=""),
               "Bearer " + "x" * 9000]
        statuses = []
        for item in bad:
            result, headers = self.expect(401, "PATCH", self.path(A, "same-id"), token=item, body={"title": "no"})
            self.assertTrue(headers["WWW-Authenticate"].startswith("Bearer"))
            statuses.append(result)
        self.assertTrue(all(status == statuses[0] for status in statuses))
        self.expect(403, "GET", self.path(A, "same-id"), token=self.token("unprovisioned"))
        self.expect(404, "POST", "/token", token=token, body={"sub": "owner"})
        self.assert_original()

    def test_unsigned_and_wrong_algorithm_denied_at_http_boundary(self):
        now = int(datetime.now(timezone.utc).timestamp())
        claims = dict(iss=ISSUER, aud=AUDIENCE, sub="owner", exp=now + 300,
                      iat=now - 2, nbf=now - 2, jti="synthetic-jti", client_id="synthetic-client")
        for algorithm, key in (("none", None), ("HS256", b"x" * 32)):
            with self.subTest(algorithm=algorithm):
                forged = "Bearer " + jwt.encode(claims, key, algorithm=algorithm,
                                                headers={"typ": "at+jwt", "kid": KID})
                self.expect(401, "PATCH", self.path(A, "same-id"), token=forged,
                            body={"title": "not allowed"})
        self.assert_original()

    def test_disposable_listener_stops_on_exit(self):
        with running_pilot(self.fixture) as (host, port):
            self.assertEqual(host, "127.0.0.1")
            self.assertNotEqual(port, self.port)
            with socket.create_connection((host, port), timeout=2):
                pass
        with self.assertRaises(OSError):
            with socket.create_connection((host, port), timeout=2):
                pass

    def test_strict_host_origin_path_content_method_and_body_size(self):
        token = self.token()
        target = self.path(A, "same-id")
        for extra in ({"Host": "external.invalid"}, {"Origin": "https://external.invalid"},
                      {"Origin": f"http://{self.host}:{self.port}"}, {"Forwarded": "host=external.invalid"},
                      {"X-Tenant": B}, {"Cookie": "session=not-supported"}):
            with self.subTest(extra=extra):
                self.expect(400, "GET", target, token=token, extra=extra)
        for path in (target + "?tenant=" + B, target + "/", target + "#fragment", target.replace("same-id", "same%2did"),
                     "//" + target.lstrip("/"), "http://127.0.0.1" + target, target + "/../same-id"):
            with self.subTest(path=path):
                self.expect(404, "GET", path, token=token, extra={"Host": f"{self.host}:{self.port}"})
        result, headers = self.expect(405, "PUT", target, token=token)
        self.assertEqual(set(headers["Allow"].split(", ")), {"GET", "PATCH", "DELETE", "POST"})
        self.expect(405, "POST", target + "/export", token=token)
        self.expect(405, "OPTIONS", target, token=token)
        self.expect(501, "TRACE", target, token=token)
        self.expect(415, "PATCH", target, token=token, raw=b'{"title":"x"}', extra={"Content-Type": "text/plain"})
        self.expect(400, "PATCH", target, token=token, raw=b'{"title":"first","title":"second"}', extra={"Content-Type": "application/json"})
        self.expect(400, "PATCH", target, token=token, raw=b'{"title": NaN}', extra={"Content-Type": "application/json"})
        self.expect(400, "PATCH", target, token=token, raw=b'{"title":"\xff"}', extra={"Content-Type": "application/json"})
        self.expect(413, "PATCH", target, token=token, raw=b"x" * (MAX_BODY_BYTES + 1), extra={"Content-Type": "application/json"})
        self.expect(400, "GET", target, token=token, raw=b"x")
        self.expect(400, "PATCH", target, token=token, raw=b"{}", extra={"Content-Type": "application/json", "Content-Encoding": "gzip"})
        self.assert_original()

    def raw(self, headers, *, method="PATCH", path=None, body=b'{}'):
        path = path or self.path(A, "same-id")
        connection = http.client.HTTPConnection(self.host, self.port, timeout=4)
        try:
            connection.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
            for name, value in headers:
                connection.putheader(name, value)
            connection.endheaders(body)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def test_duplicate_credential_and_conflicting_framing_rejected(self):
        basic = [("Host", f"{self.host}:{self.port}"), ("Authorization", self.token()),
                 ("Content-Type", "application/json"), ("Content-Length", "2")]
        self.assertEqual(self.raw(basic + [("authorization", self.token("viewer"))])[0], 401)
        self.assertEqual(self.raw(basic + [("Host", "external.invalid")])[0], 400)
        self.assertEqual(self.raw(basic + [("Content-Length", "2")])[0], 400)
        self.assertEqual(self.raw(basic + [("Transfer-Encoding", "chunked")])[0], 400)
        self.assertEqual(self.raw(basic + [("Content-Type", "application/json")])[0], 415)
        self.assertEqual(self.raw(basic + [("Expect", "100-continue")])[0], 417)
        self.assert_original()

    def test_credential_and_payload_not_logged_or_echoed(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        token = self.token()
        secret_title = "synthetic-never-log-this"
        with redirect_stdout(stdout), redirect_stderr(stderr):
            self.expect(403, "PATCH", self.path(B, "same-id"), token=token, body={"title": secret_title})
            result, _ = self.expect(401, "GET", self.path(A, "same-id"), token="Bearer invalid-credential")
        self.assertEqual(stdout.getvalue() + stderr.getvalue(), "")
        self.assertNotIn("invalid-credential", json.dumps(result))
        self.assertNotIn(secret_title, json.dumps(result))


if __name__ == "__main__":
    unittest.main()
