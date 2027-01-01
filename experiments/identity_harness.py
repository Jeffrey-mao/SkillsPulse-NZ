"""Isolated synthetic identity + tenant authorization experiment (no network).

This is NOT imported by the desktop application and is not a production identity
provider or middleware. The trusted provisioner and signing key are outside the
gateway. Cryptographic JWT verification is delegated to maintained libraries.
"""
from dataclasses import dataclass, replace
import re
from threading import RLock
from typing import Iterable, Mapping

import jwt
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey

from experiments.rbac_policy import ROLES, Principal, Resource, allowed


class AuthenticationDenied(PermissionError):
    """Generic invalid/absent credential; details are deliberately not disclosed."""
    def __init__(self):
        super().__init__("Authentication denied")


class AuthorizationDenied(PermissionError):
    """Uniform denial for disallowed, unavailable, and unknown objects."""
    def __init__(self):
        super().__init__("Operation denied")


# Restricted identifiers are a synthetic harness contract, not a claim that
# real OIDC subject identifiers or all tenant IDs have this syntax.
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
_MAX_BEARER_LENGTH = 8192
_MAX_TOKEN_LIFETIME_SECONDS = 900


def _identifier(value):
    return isinstance(value, str) and bool(_ID.fullmatch(value))


@dataclass(frozen=True)
class VerifiedIdentity:
    issuer: str
    subject: str


class IdentityVerifier:
    """Verify a deliberately narrow synthetic JWT access-token profile.

    Trust is pinned at construction, not derived from token headers. This
    harness uses one trusted RSA public key rather than production JWKS fetching.
    """
    def __init__(self, *, issuer, audience, key_id, public_key):
        if (
            not isinstance(issuer, str) or not issuer.startswith("https://")
            or not isinstance(audience, str) or not audience
            or not _identifier(key_id)
            or not isinstance(public_key, RSAPublicKey) or public_key.key_size < 2048
        ):
            raise ValueError("Invalid pinned synthetic verifier configuration")
        self._issuer = issuer
        self._audience = audience
        self._key_id = key_id
        self._public_key = public_key

    def authenticate(self, authorization):
        """Return only a verified issuer/subject; ignore token roles/tenant claims."""
        if (
            not isinstance(authorization, str)
            or not authorization.startswith("Bearer ")
            or len(authorization) > _MAX_BEARER_LENGTH
        ):
            raise AuthenticationDenied()
        token = authorization[len("Bearer "):]
        if not token or any(character.isspace() for character in token):
            raise AuthenticationDenied()
        try:
            result = jwt.decode_complete(
                token,
                self._public_key,
                algorithms=["RS256"],
                issuer=self._issuer,
                audience=self._audience,
                leeway=0,
                options={
                    "require": ["iss", "sub", "aud", "exp", "iat", "nbf", "jti",
                                "client_id"],
                    "verify_signature": True,
                    "verify_iss": True,
                    "verify_aud": True,
                    "strict_aud": True,
                    "verify_exp": True,
                    "verify_iat": True,
                    "verify_nbf": True,
                },
            )
        except (jwt.PyJWTError, ValueError, TypeError, OverflowError):
            raise AuthenticationDenied() from None
        header = result["header"]
        claims = result["payload"]
        # Reject ID tokens/unknown JOSE features (including key URLs). No key or
        # algorithm choice comes from attacker-controlled header fields.
        if header != {"alg": "RS256", "kid": self._key_id, "typ": "at+jwt"}:
            raise AuthenticationDenied()
        if (
            not _identifier(claims["sub"])
            or not _identifier(claims["jti"])
            or not _identifier(claims["client_id"])
            or any(type(claims[label]) is not int for label in ("exp", "iat", "nbf"))
            or claims["exp"] <= max(claims["iat"], claims["nbf"])
            or claims["exp"] - claims["iat"] > _MAX_TOKEN_LIFETIME_SECONDS
        ):
            raise AuthenticationDenied()
        return VerifiedIdentity(claims["iss"], claims["sub"])


class InMemoryDirectory:
    """Independent synthetic fixture directory, not an end-user admin interface.

    Mutation here denotes trusted provisioning only. Operations in the gateway
    re-read membership each time and share the lock with trusted changes.
    """
    def __init__(self, memberships: Mapping[tuple[str, str, str], Iterable[str]]):
        self._lock = RLock()
        self._memberships = {}
        for (issuer, subject, tenant), roles in memberships.items():
            self.set_roles(issuer, subject, tenant, roles)

    def set_roles(self, issuer, subject, tenant, roles):
        selected = frozenset(roles)
        if (
            not isinstance(issuer, str) or not issuer.startswith("https://")
            or not _identifier(subject) or not _identifier(tenant)
            or not selected or not selected <= ROLES
        ):
            raise ValueError("Invalid synthetic membership")
        with self._lock:
            self._memberships[(issuer, subject, tenant)] = selected

    def revoke(self, issuer, subject, tenant):
        with self._lock:
            self._memberships.pop((issuer, subject, tenant), None)

    def principal(self, identity, tenant):
        with self._lock:
            roles = self._memberships.get((identity.issuer, identity.subject, tenant))
            if not roles:
                raise AuthorizationDenied()
            return Principal(tenant, identity.subject, roles)

    def contains(self, issuer, subject, tenant):
        with self._lock:
            return (issuer, subject, tenant) in self._memberships

    def members(self, issuer, tenant):
        with self._lock:
            return tuple(sorted(
                subject for member_issuer, subject, member_tenant in self._memberships
                if member_issuer == issuer and member_tenant == tenant
            ))


def _title(value):
    return (
        isinstance(value, str) and 1 <= len(value) <= 100
        and value == value.strip()
        and all(character.isprintable() for character in value)
    )


@dataclass(frozen=True)
class PilotBoard:
    organization: str
    board_id: str
    owner: str
    title: str
    shared_subjects: frozenset[str] = frozenset()

    def __post_init__(self):
        if (
            not all(_identifier(v) for v in (self.organization, self.board_id, self.owner))
            or not _title(self.title)
            or not isinstance(self.shared_subjects, frozenset)
            or not all(_identifier(subject) for subject in self.shared_subjects)
        ):
            raise ValueError("Invalid synthetic board")

    def resource(self):
        return Resource(self.organization, self.owner, self.shared_subjects)


@dataclass(frozen=True)
class BoardView:
    organization: str
    board_id: str
    title: str


def _view(board):
    # Return only the permitted board projection, not the internal share ACL.
    return BoardView(board.organization, board.board_id, board.title)


class PilotGateway:
    """In-process, authenticated operations on synthetic resources.

    No HTTP layer, cookies, sessions, key issuance, persistence, or desktop
    integration. A tenant identifier supplied by the caller is only a requested
    scope, never the authority: it must match current server-side membership.
    """
    _BOARD_ACTIONS = {"read_board", "export_board", "edit_board", "share_board",
                      "delete_board", "create_board"}
    _PAYLOADS = {"create_board": {"title"}, "edit_board": {"title"},
                 "share_board": {"share_subject"}}

    def __init__(self, verifier, directory, boards=()):
        if not isinstance(verifier, IdentityVerifier) or not isinstance(directory, InMemoryDirectory):
            raise ValueError("Pinned verifier and independent directory required")
        self._verifier = verifier
        self._directory = directory
        self._boards = {}
        for board in boards:
            if not isinstance(board, PilotBoard):
                raise ValueError("Invalid synthetic board fixture")
            key = (board.organization, board.board_id)
            if key in self._boards:
                raise ValueError("Duplicate synthetic board fixture")
            self._boards[key] = board

    def _tenant_boards(self, tenant):
        return (board for (org, _), board in sorted(self._boards.items()) if org == tenant)

    def execute(self, authorization, action, tenant, board_id=None, **payload):
        identity = self._verifier.authenticate(authorization)
        if (
            not _identifier(tenant) or not isinstance(action, str)
            or set(payload) != self._PAYLOADS.get(action, set())
        ):
            raise AuthorizationDenied()
        if action in self._BOARD_ACTIONS:
            if not _identifier(board_id):
                raise AuthorizationDenied()
        elif board_id is not None:
            raise AuthorizationDenied()

        # Revalidate current membership on every operation, with the same lock
        # as the directory's trusted provisioning changes. Tenant-scoped lookup
        # and authorized mutation occur within the same in-process critical section.
        with self._directory._lock:
            principal = self._directory.principal(identity, tenant)
            context = Resource(tenant, identity.subject)
            if action == "list_members":
                if not allowed(principal, "manage_members", context):
                    raise AuthorizationDenied()
                return self._directory.members(identity.issuer, tenant)
            if action == "list_boards":
                if not allowed(principal, "read_aggregate", context):
                    raise AuthorizationDenied()
                return tuple(
                    _view(board)
                    for board in self._tenant_boards(tenant)
                    if allowed(principal, "read_board", board.resource())
                )
            if action not in self._BOARD_ACTIONS:
                raise AuthorizationDenied()

            key = (tenant, board_id)
            current = self._boards.get(key)
            if action == "create_board":
                if current is not None or not allowed(principal, action, context):
                    raise AuthorizationDenied()
                if not _title(payload["title"]):
                    raise AuthorizationDenied()
                record = PilotBoard(tenant, board_id, identity.subject, payload["title"])
                self._boards[key] = record
                return _view(record)

            if current is None or not allowed(principal, action, current.resource()):
                raise AuthorizationDenied()
            if action == "read_board":
                return _view(current)
            if action == "export_board":
                return {
                    "organization": current.organization,
                    "board_id": current.board_id,
                    "title": current.title,
                }
            if action == "edit_board":
                if not _title(payload["title"]):
                    raise AuthorizationDenied()
                record = replace(current, title=payload["title"])
                self._boards[key] = record
                return _view(record)
            if action == "share_board":
                subject = payload["share_subject"]
                if not _identifier(subject) or not self._directory.contains(
                    identity.issuer, subject, tenant
                ):
                    raise AuthorizationDenied()
                record = replace(current, shared_subjects=current.shared_subjects | {subject})
                self._boards[key] = record
                return _view(record)
            if action == "delete_board":
                del self._boards[key]
                return True
            raise AuthorizationDenied()
