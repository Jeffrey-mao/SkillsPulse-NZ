"""Phase7, actual loopback HTTP authorization experiment, never a product API.

No CLI/listener is started by import. The context manager binds one ephemeral local
IPv4 socket for synthetic tests. No real identities, credentials, or data permitted.
Cryptography and scoped policy remain in the already tested Phase6 gateway.
"""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import re
import socket
from socketserver import TCPServer
from threading import Thread

from experiments.identity_harness import (
    AuthenticationDenied, AuthorizationDenied, BoardView, PilotGateway,
)

MAX_BODY_BYTES = 4096
_MAX_HEADER_BYTES = 16384
_ID = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}"
_ROUTE = re.compile(
    rf"/v1/tenants/(?P<tenant>{_ID})/(?P<resource>members|boards)"
    rf"(?:/(?P<board>{_ID})(?:/(?P<special>export|share))?)?"
)
_HTTP_TOKEN = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
_ERROR_MESSAGES = {
    400: "Invalid request",
    401: "Authentication denied",
    403: "Operation denied",
    404: "Not found",
    405: "Method not allowed",
    408: "Request timeout",
    413: "Request too large",
    414: "Request target too long",
    415: "Unsupported content type",
    417: "Expectation failed",
    431: "Request headers too large",
    500: "Operation unavailable",
    501: "Method not implemented",
    505: "HTTP version not supported",
}


class _BadRequest(Exception):
    def __init__(self, status):
        self.status = status


def _unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field")
        result[key] = value
    return result


def _reject_constant(_):
    raise ValueError("Non-finite JSON number")


class _LoopbackServer(HTTPServer):
    # No host/port configuration is exposed by the factory. On platforms that
    # provide it, enforce exclusive socket ownership before bind.
    allow_reuse_address = False

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        # The stdlib HTTPServer implementation performs getfqdn(); avoid even
        # hostname resolution in the disposable loopback fixture.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(2.0)
        return connection, address

    def handle_error(self, request, client_address):
        # The fixture never prints tracebacks/request contents or credentials.
        pass


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "SyntheticPilot"
    sys_version = ""

    def version_string(self):
        return "SyntheticPilot"

    def log_message(self, format, *args):
        pass

    def log_request(self, code="-", size="-"):
        pass

    def log_error(self, format, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        # Base parser errors may contain request-supplied method/path/header text.
        # Never reflect it or emit the default HTML response.
        if code not in _ERROR_MESSAGES:
            code = 400
        self._error(code)

    def handle_expect_100(self):
        self._error(417)
        return False

    def _reply(self, status, content, extra=()):
        self.close_connection = True
        body = json.dumps(content, ensure_ascii=False, allow_nan=False,
                          separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Connection", "close")
        self.send_header("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        for key, value in extra:
            self.send_header(key, value)
        self.end_headers()
        if getattr(self, "command", None) != "HEAD":
            self.wfile.write(body)

    def _error(self, status, extra=()):
        if status == 401:
            extra = tuple(extra) + (("WWW-Authenticate", 'Bearer realm="synthetic-pilot"'),)
        self._reply(status, {"error": _ERROR_MESSAGES[status]}, extra)

    def _all(self, name):
        return self.headers.get_all(name, [])

    def _validate_headers(self):
        if self.request_version != "HTTP/1.1":
            raise _BadRequest(505)
        if self.headers.defects:
            raise _BadRequest(400)
        size = 0
        for key, value in self.headers.items():
            size += len(key) + len(value) + 4
            if not _HTTP_TOKEN.fullmatch(key) or not value.isascii() or not all(
                " " <= char <= "~" for char in value
            ):
                raise _BadRequest(400)
            # Direct programmatic bearer clients only. No reverse proxy, browser,
            # cookie, or forwarded/client-supplied identity trust.
            normalized = key.lower()
            if normalized in {"origin", "cookie", "forwarded", "proxy-authorization", "x-role", "x-roles"} or normalized.startswith(
                ("x-forwarded-", "x-tenant", "x-user", "x-subject", "x-org", "x-authenticated")
            ):
                raise _BadRequest(400)
        if size > _MAX_HEADER_BYTES:
            raise _BadRequest(431)
        if self._all("Host") != [f"127.0.0.1:{self.server.server_port}"]:
            raise _BadRequest(400)
        # No streaming, request compression, ambiguous framing, or expectation.
        if self._all("Transfer-Encoding") or self._all("Content-Encoding"):
            raise _BadRequest(400)
        if self._all("Expect"):
            raise _BadRequest(417)
        if len(self._all("Content-Length")) > 1:
            raise _BadRequest(400)

    def _route(self):
        # BaseHTTPRequestHandler normalizes leading // in some Python versions;
        # ensure the raw origin-form target matches exactly, no percent-decoding,
        # absolute-form URI, query/fragment, slash alias, or dot-path traversal.
        request = self.requestline.split(" ")
        if (len(request) != 3 or request[0] != self.command or request[1] != self.path
                or request[2] != self.request_version or not self.path.isascii()):
            raise _BadRequest(404)
        match = _ROUTE.fullmatch(self.path)
        if match is None:
            raise _BadRequest(404)
        tenant, resource, board, special = match.group("tenant", "resource", "board", "special")
        if resource == "members":
            if board or special:
                raise _BadRequest(404)
            actions = {"GET": "list_members"}
        elif not board:
            actions = {"GET": "list_boards"}
        elif special == "export":
            actions = {"GET": "export_board"}
        elif special == "share":
            actions = {"POST": "share_board"}
        else:
            actions = {"GET": "read_board", "POST": "create_board",
                       "PATCH": "edit_board", "DELETE": "delete_board"}
        if self.command not in actions:
            self._error(405, (("Allow", ", ".join(actions)),))
            return None
        return tenant, board, actions[self.command]

    def _payload(self, action):
        required = {"create_board": {"title"}, "edit_board": {"title"},
                    "share_board": {"share_subject"}}.get(action)
        lengths = self._all("Content-Length")
        if lengths:
            length_text = lengths[0]
            if not re.fullmatch(r"[0-9]{1,10}", length_text):
                raise _BadRequest(400)
            length = int(length_text)
        else:
            length = 0
        if required is None:
            if length != 0 or self._all("Content-Type"):
                raise _BadRequest(400)
            return {}
        types = self._all("Content-Type")
        if len(types) != 1 or types[0].lower() != "application/json":
            raise _BadRequest(415)
        if not lengths or length <= 0:
            raise _BadRequest(400)
        if length > MAX_BODY_BYTES:
            raise _BadRequest(413)
        try:
            raw = self.rfile.read(length)
        except (TimeoutError, socket.timeout):
            raise _BadRequest(408) from None
        if len(raw) != length:
            raise _BadRequest(400)
        try:
            payload = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields,
                                 parse_constant=_reject_constant)
        except (ValueError, UnicodeError, RecursionError):
            raise _BadRequest(400) from None
        if type(payload) is not dict or set(payload) != required or any(
            not isinstance(value, str) for value in payload.values()
        ):
            raise _BadRequest(400)
        return payload

    @staticmethod
    def _project(action, result):
        # Expose only Phase6's narrow permitted board projection. Never serialize
        # the membership directory, token, gateway object, or the internal share ACL.
        keys = ("organization", "board_id", "title")
        if action == "list_boards":
            return [{key: getattr(item, key) for key in keys} for item in result]
        if action == "list_members":
            return list(result)
        if action == "delete_board":
            return {"deleted": result is True}
        if action == "export_board":
            return {key: result[key] for key in keys}
        if isinstance(result, BoardView):
            return {key: getattr(result, key) for key in keys}
        raise RuntimeError("Unexpected gateway result")

    def _handle(self):
        self.close_connection = True
        try:
            self._validate_headers()
            route = self._route()
            if route is None:
                return
            tenant, board, action = route
            credentials = self._all("Authorization")
            if len(credentials) != 1:
                raise AuthenticationDenied()
            payload = self._payload(action)
            result = self.server.gateway.execute(credentials[0], action, tenant, board, **payload)
            projection = self._project(action, result)
        except _BadRequest as exc:
            self._error(exc.status)
            return
        except AuthenticationDenied:
            self._error(401)
            return
        except AuthorizationDenied:
            self._error(403)
            return
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            # No mutation retry and no sensitive exception logging.
            return
        except Exception:
            self._error(500)
            return
        self._reply(201 if action == "create_board" else 200, {"data": projection})

    do_GET = _handle
    do_POST = _handle
    do_PATCH = _handle
    do_DELETE = _handle
    do_HEAD = _handle
    do_OPTIONS = _handle
    do_PUT = _handle


@contextmanager
def running_pilot(gateway):
    """Run a disposable synthetic HTTP fixture on 127.0.0.1:0; stop on exit."""
    if not isinstance(gateway, PilotGateway):
        raise ValueError("The synthetic PilotGateway is required")
    with _LoopbackServer(("127.0.0.1", 0), _Handler) as server:
        server.gateway = gateway
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        thread.start()
        try:
            yield server.server_address
        finally:
            server.shutdown()
            thread.join(timeout=3.0)
            if thread.is_alive():
                raise RuntimeError("Synthetic pilot cleanup failed")
