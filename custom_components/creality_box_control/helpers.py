"""Shared validation and identifier helpers for creality_box_control."""

from __future__ import annotations

import hashlib
import ipaddress
import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pydantic import SecretStr

_HOSTNAME_RE = re.compile(
    r"^(?=.{1,253}$)(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.(?!-)[A-Za-z0-9-]{1,63}(?<!-))*$"
)
_DID_HASH_LENGTH = 32


class InvalidHostError(ValueError):
    """Raised when the provided host is not a valid IP address or hostname."""


def validate_host(raw_host: str) -> str:
    """Validate and normalize an IPv4/IPv6 address or RFC 1123 hostname."""
    host = raw_host.strip()
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        candidate = host.removesuffix(".")
        if (
            not _HOSTNAME_RE.fullmatch(candidate)
            or candidate.rsplit(".", maxsplit=1)[-1].isdigit()
        ):
            msg = f"Invalid IP address or hostname: {raw_host!r}"
            raise InvalidHostError(msg) from None
        return candidate.lower()

    if (
        addr.is_unspecified
        or addr.is_multicast
        or (isinstance(addr, ipaddress.IPv6Address) and addr.scope_id is not None)
    ):
        msg = f"Unsupported IP address: {raw_host!r}"
        raise InvalidHostError(msg)

    return str(addr)


def format_host_port(host: str, port: int) -> str:
    """Format a normalized host and port into an unambiguous RFC 3986 host:port."""
    if ":" in host:
        return f"[{host}]:{port}"
    return f"{host}:{port}"


def derive_did_identifier(did_string: SecretStr) -> str:
    """Derive a non-reversible deterministic device ID from a SecretStr DID."""
    raw_did = did_string.get_secret_value().strip()
    if not raw_did:
        return ""
    return hashlib.sha256(raw_did.encode("utf-8")).hexdigest()[:_DID_HASH_LENGTH]
