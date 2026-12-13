"""Tests for shared validation and identifier helpers."""

from __future__ import annotations

import hashlib

import pytest
from pydantic import SecretStr

from custom_components.creality_box_control.helpers import (
    InvalidHostError,
    derive_did_identifier,
    format_host_port,
    validate_host,
)


@pytest.mark.parametrize(
    ("raw_host", "expected"),
    [
        ("192.168.1.50", "192.168.1.50"),
        ("  192.168.1.50  ", "192.168.1.50"),
        ("2001:0db8::1", "2001:db8::1"),
        ("creality-box.local", "creality-box.local"),
        ("CR-BOX.LOCAL.", "cr-box.local"),
        ("printer01", "printer01"),
    ],
)
def test_validate_host_valid(raw_host: str, expected: str) -> None:
    """Test valid IPv4, IPv6, and RFC 1123 hostnames are normalized."""
    assert validate_host(raw_host) == expected


@pytest.mark.parametrize(
    "raw_host",
    [
        "",
        "   ",
        ".",
        "creality-box.local..",
        "http://192.168.1.50",
        "192.168.1.50/admin",
        "user@192.168.1.50",
        "-badhost",
        "bad host",
        "999.999.999.999",
        "12345",
        "0.0.0.0",  # noqa: S104
        "::",
        "224.0.0.1",
        "ff02::1",
        "fe80::1%eth0",
    ],
)
def test_validate_host_invalid(raw_host: str) -> None:
    """Test invalid, unspecified, multicast, zoned, or numeric-TLD hosts fail."""
    with pytest.raises(InvalidHostError):
        validate_host(raw_host)


@pytest.mark.parametrize(
    ("host", "port", "expected"),
    [
        ("192.168.1.50", 81, "192.168.1.50:81"),
        ("creality-box.local", 8080, "creality-box.local:8080"),
        ("2001:db8::1", 81, "[2001:db8::1]:81"),
    ],
)
def test_format_host_port(host: str, port: int, expected: str) -> None:
    """Test RFC 3986 host:port formatting for IPv4, hostname, and IPv6."""
    assert format_host_port(host, port) == expected


def test_derive_did_identifier_hashes_secret() -> None:
    """Test DID identifier is a deterministic SHA-256 prefix without raw secret."""
    secret = SecretStr("  SENSITIVE-DID-12345  ")
    result = derive_did_identifier(secret)
    expected = hashlib.sha256(b"SENSITIVE-DID-12345").hexdigest()[:32]

    assert result == expected
    assert "SENSITIVE-DID-12345" not in result


@pytest.mark.parametrize("raw_value", ["", "   "])
def test_derive_did_identifier_blank(raw_value: str) -> None:
    """Test blank SecretStr yields an empty identifier."""
    assert derive_did_identifier(SecretStr(raw_value)) == ""
