"""Resolve Sandbox bearer credentials against the startup configuration."""

import json
import re
from dataclasses import dataclass
from hashlib import sha256
from secrets import compare_digest


@dataclass(frozen=True)
class SandboxIdentity:
    role: str
    actor_id: str | None = None
    actor_kind: str | None = None


def credential_digest(token: str) -> bytes:
    return sha256(token.encode()).digest()


def configured_identities(config: str) -> dict[bytes, SandboxIdentity]:
    try:
        entries = json.loads(config)
    except (ValueError, RecursionError):
        raise RuntimeError("Invalid BAIOS Sandbox identity configuration") from None
    if not isinstance(entries, list) or not entries:
        raise RuntimeError("Configure at least one BAIOS Sandbox identity")

    identities = {}
    actor_ids = set()
    for entry in entries:
        if not isinstance(entry, dict) or entry.keys() != {"id", "kind", "role", "token"}:
            raise RuntimeError("Invalid BAIOS Sandbox identity entry")
        actor_id, kind, role, token = (entry[key] for key in ("id", "kind", "role", "token"))
        if (
            not isinstance(actor_id, str)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", actor_id)
            or kind not in ("user", "service")
            or role not in ("reader", "writer", "owner")
            or (role == "owner" and kind != "user")
            or not isinstance(token, str)
            or not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token)
        ):
            raise RuntimeError("Invalid BAIOS Sandbox identity entry")

        digest = credential_digest(token)
        if actor_id in actor_ids or digest in identities:
            raise RuntimeError("Use distinct BAIOS Sandbox identity IDs and credentials")
        actor_ids.add(actor_id)
        identities[digest] = SandboxIdentity(role, actor_id, kind)
    return identities


def authenticate_token(
    token: str, identities: dict[bytes, SandboxIdentity]
) -> SandboxIdentity | None:
    candidate = credential_digest(token)
    identity = None
    for digest, configured_identity in identities.items():
        if compare_digest(candidate, digest):
            identity = configured_identity
    return identity
