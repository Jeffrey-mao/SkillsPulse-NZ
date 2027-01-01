"""Actual loopback-only HTTP metrics and defensive-boundary tests; synthetic data."""
import http.client
import io
import json
import socket
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from unittest.mock import patch

try:
    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa
except ImportError as exc:
    raise unittest.SkipTest("Optional isolated HTTP pilot dependencies unavailable") from exc

from experiments.identity_harness import IdentityVerifier, InMemoryDirectory, PilotBoard, PilotGateway
from experiments.tenant_http_pilot import observed_pilot, MAX_BODY_BYTES, MAX_TARGET_BYTES

ISSUER = "https://synthetic-observation.invalid/"
AUDIENCE = "synthetic-observation-api"
KID = "observation-key"
ORG = "private-fixture-tenant-marker"
OTHER = "private-fixture-other-tenant"
OWNER = "private-fixture-owner-marker"
OUTSIDER = "private-fixture-outsider-marker"
BOARD = "private-fixture-board-marker"
TITLE = "private fixture board title marker"


class TenantHTTPObservabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.signer = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        directory = InMemoryDirectory({(ISSUER, OWNER, ORG): {"analyst"},
                                       (ISSUER, OUTSIDER, OTHER): {"manager"}})
        self.gateway = PilotGateway(
            IdentityVerifier(issuer=ISSUER, audience=AUDIENCE, key_id=KID,
                             public_key=self.signer.public_key()),
            directory, (PilotBoard(ORG, BOARD, OWNER, TITLE),),
        )
        self.pilot = observed_pilot(self.gateway)
        self.host, self.port, self.metrics = self.pilot.__enter__()
        self.addCleanup(self.pilot.__exit__, None, None, None)
        self.path = f"/v1/tenants/{ORG}/boards/{BOARD}"
        self.owner = self.token(OWNER)

    def token(self, sub):
        now = int(datetime.now(timezone.utc).timestamp())
        return "Bearer " + jwt.encode(
            dict(iss=ISSUER, aud=AUDIENCE, sub=sub, exp=now + 60, iat=now - 2,
                 nbf=now - 2, jti="private-fixture-jti-marker", client_id="private-fixture-client"),
            self.signer, algorithm="RS256", headers={"kid": KID, "typ": "at+jwt"},
        )

    def request(self, method, path, *, token=None, body=None, raw=None, headers=None):
        values = {"Authorization": token} if token is not None else {}
        values.update(headers or {})
        if body is not None:
            raw = json.dumps(body).encode("utf-8")
            values.setdefault("Content-Type", "application/json")
        connection = http.client.HTTPConnection(self.host, self.port, timeout=6)
        try:
            connection.request(method, path, body=raw, headers=values)
            response = connection.getresponse()
            result = response.read()
            return response.status, json.loads(result) if result else None
        finally:
            connection.close()

    def wait_for_metrics(self, expected):
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            snapshot = self.metrics.snapshot()
            if snapshot["handled_connections"] >= expected:
                self.assertEqual(snapshot["handled_connections"], expected)
                return snapshot
            time.sleep(0.01)
        self.fail("HTTP handler telemetry did not finish")

    def assert_conservation(self, snapshot):
        n = snapshot["handled_connections"]
        self.assertEqual(sum(snapshot["outcomes"].values()), n)
        self.assertEqual(sum(snapshot["latency_ms_buckets"].values()), n)
        self.assertEqual(sum(snapshot["statuses"].values()) + snapshot["outcomes"]["no_response"]
                         + snapshot["outcomes"]["transport_error"]
                         + snapshot["outcomes"]["handler_failure"], n)
        self.assertFalse(snapshot["saturated"])

    def test_actual_metrics_privacy_detached_and_no_http_metrics_endpoint(self):
        initial = self.metrics.snapshot()
        self.assertEqual(initial["handled_connections"], 0)
        original, _ = self.request("GET", self.path, token=self.owner)
        self.assertEqual(original, 200)
        self.assertEqual(self.request("POST", self.path + "-new", token=self.owner,
                                      body={"title": "private-fixture-created-title"})[0], 201)
        self.assertEqual(self.request("GET", self.path, token="Bearer private-fixture-bad-token")[0], 401)
        self.assertEqual(self.request("PATCH", self.path, token=self.token(OUTSIDER),
                                      body={"title": "private-fixture-denied-title"})[0], 403)
        self.assertEqual(self.request("GET", self.path + "?private-fixture-query", token=self.owner)[0], 404)
        self.assertEqual(self.request("PUT", self.path, token=self.owner)[0], 405)
        self.assertEqual(self.request("PATCH", self.path, token=self.owner,
                                      body={"unexpected": "private-fixture-payload"})[0], 400)
        status, data = self.request("GET", self.path, token=self.owner)
        self.assertEqual((status, data["data"]["title"]), (200, TITLE))
        snapshot = self.wait_for_metrics(8)
        self.assertEqual({k: snapshot["statuses"][k] for k in ("200", "201", "401", "403", "404", "405", "400")},
                         {"200": 2, "201": 1, "401": 1, "403": 1, "404": 1, "405": 1, "400": 1})
        self.assertEqual(snapshot["outcomes"]["authentication_denied"], 1)
        self.assertEqual(snapshot["outcomes"]["authorization_denied"], 1)
        self.assert_conservation(snapshot)
        serialized = json.dumps(snapshot, sort_keys=True)
        for marker in ("private-fixture", TITLE, self.owner, self.path, "127.0.0.1", str(self.port)):
            self.assertNotIn(marker, serialized)
        snapshot["statuses"]["200"] = 99999
        snapshot["outcomes"].clear()
        self.assertEqual(self.metrics.snapshot()["statuses"]["200"], 2)
        self.assertTrue(self.metrics.snapshot()["outcomes"])
        self.assertEqual(self.request("GET", "/metrics", token=self.owner), (404, {"error": "Not found"}))
        self.wait_for_metrics(9)

    def test_http_size_boundaries_recovery_and_unchanged_content(self):
        json_body = b'{"title":"At permitted body limit"}'
        exact = json_body + b" " * (MAX_BODY_BYTES - len(json_body))
        self.assertEqual(self.request("POST", self.path + "-exact", token=self.owner, raw=exact,
                                      headers={"Content-Type": "application/json"})[0], 201)
        self.assertEqual(self.request("PATCH", self.path, token=self.owner, raw=exact + b" ",
                                      headers={"Content-Type": "application/json"})[0], 413)
        self.assertEqual(self.request("GET", self.path, token=self.owner,
                                      headers={"X-Diagnostic": "x" * 17000})[0], 431)
        self.assertEqual(self.request("GET", "/" + "t" * (MAX_TARGET_BYTES - 1), token=self.owner)[0], 404)
        self.assertEqual(self.request("GET", "/" + "t" * MAX_TARGET_BYTES, token=self.owner)[0], 414)
        # Actual duplicate framing on a raw HTTP request, no payload or values reflected.
        connection = http.client.HTTPConnection(self.host, self.port, timeout=6)
        try:
            connection.putrequest("PATCH", self.path)
            connection.putheader("Authorization", self.owner)
            connection.putheader("Content-Type", "application/json")
            connection.putheader("Content-Length", "2")
            connection.putheader("Content-Length", "2")
            connection.endheaders(b"{}")
            response = connection.getresponse()
            self.assertEqual(response.status, 400)
            response.read()
        finally:
            connection.close()
        status, data = self.request("GET", self.path, token=self.owner)
        self.assertEqual((status, data["data"]["title"]), (200, TITLE))
        metrics = self.wait_for_metrics(7)
        for label in ("body_limit", "header_limit", "target_limit", "invalid_request"):
            self.assertEqual(metrics["outcomes"][label], 1)
        self.assert_conservation(metrics)

    def test_real_body_timeout_parser_timeout_and_next_request_recovery(self):
        # Announce more bytes than supplied. Server waits on real socket's 2s read timeout.
        status, data = self.request("PATCH", self.path, token=self.owner, raw=b'{"title":"no',
                                    headers={"Content-Type": "application/json", "Content-Length": "80"})
        self.assertEqual((status, data), (408, {"error": "Request timeout"}))
        # Start but do not terminate the HTTP header section. Base parser silently times out.
        with socket.create_connection((self.host, self.port), timeout=6) as client:
            client.sendall(f"GET {self.path} HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\n".encode("ascii"))
            self.assertEqual(client.recv(4096), b"")
        status, data = self.request("GET", self.path, token=self.owner)
        self.assertEqual((status, data["data"]["title"]), (200, TITLE))
        snapshot = self.wait_for_metrics(3)
        self.assertEqual(snapshot["statuses"]["408"], 1)
        self.assertEqual(snapshot["outcomes"]["request_timeout"], 1)
        self.assertEqual(snapshot["outcomes"]["no_response"], 1)
        self.assertGreaterEqual(snapshot["latency_ms_buckets"]["500_to_2000ms"] +
                                snapshot["latency_ms_buckets"]["over_2000ms"], 2)
        self.assert_conservation(snapshot)

    def test_parser_method_and_expect_denials_are_measured_with_no_logs(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            self.assertEqual(self.request("TRACE", self.path, token=self.owner)[0], 501)
            self.assertEqual(self.request("PATCH", self.path, token=self.owner, body={"title": "denied"},
                                          headers={"Expect": "100-continue"})[0], 417)
            with socket.create_connection((self.host, self.port), timeout=6):
                pass
            self.assertEqual(self.request("GET", self.path, token=self.owner)[0], 200)
        self.assertEqual(stdout.getvalue() + stderr.getvalue(), "")
        snapshot = self.wait_for_metrics(4)
        self.assertEqual(snapshot["outcomes"]["method_not_implemented"], 1)
        self.assertEqual(snapshot["outcomes"]["expectation_denied"], 1)
        self.assertEqual(snapshot["outcomes"]["no_response"], 1)
        self.assert_conservation(snapshot)

    def test_simulated_gateway_failure_over_http_is_static_and_counted(self):
        # Fault injection is local test instrumentation, not a remote attack or
        # real backend failure; the HTTP request and response are still actual.
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr), patch.object(
                self.gateway, "execute", side_effect=RuntimeError("private-fixture-internal-detail")):
            self.assertEqual(self.request("GET", self.path, token=self.owner),
                             (500, {"error": "Operation unavailable"}))
        self.assertEqual(stdout.getvalue() + stderr.getvalue(), "")
        status, data = self.request("GET", self.path, token=self.owner)
        self.assertEqual((status, data["data"]["title"]), (200, TITLE))
        snapshot = self.wait_for_metrics(2)
        self.assertEqual(snapshot["statuses"]["500"], 1)
        self.assertEqual(snapshot["outcomes"]["operation_unavailable"], 1)
        self.assertNotIn("private-fixture-internal-detail", json.dumps(snapshot))
        self.assert_conservation(snapshot)

    def test_fixed_keys_saturation_and_independent_server_snapshot(self):
        initial = self.metrics.snapshot()
        with patch("experiments.tenant_http_pilot.MAX_TELEMETRY_COUNT", 3):
            for i in range(8):
                self.assertEqual(self.request("GET", f"/untrusted-dynamic-route-{i}", token=self.owner)[0], 404)
            # The count saturates, but sending a final successful request confirms the server remains usable.
            self.assertEqual(self.request("GET", self.path, token=self.owner)[0], 200)
            snapshot = self.wait_for_metrics(3)
            self.assertTrue(snapshot["saturated"])
            self.assertEqual(snapshot["statuses"]["404"], 3)
            for field in ("statuses", "outcomes", "latency_ms_buckets"):
                self.assertEqual(set(snapshot[field]), set(initial[field]))
                self.assertTrue(all(0 <= value <= 3 for value in snapshot[field].values()))
            self.assertNotIn("untrusted-dynamic-route", json.dumps(snapshot))
        with observed_pilot(self.gateway) as (_, _, independent):
            self.assertEqual(independent.snapshot(), initial)


if __name__ == "__main__":
    unittest.main()
