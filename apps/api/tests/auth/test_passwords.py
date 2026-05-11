"""Unit tests for ``bryggeriet_api.auth.passwords`` (no DB)."""

from __future__ import annotations

from bryggeriet_api.auth.passwords import (
    hash_password,
    needs_rehash,
    verify_password,
)


def test_hash_and_verify() -> None:
    hashed = hash_password("correct horse battery staple")
    assert hashed != "correct horse battery staple"
    assert verify_password(hashed, "correct horse battery staple") is True
    assert verify_password(hashed, "wrong password") is False


def test_needs_rehash_false() -> None:
    hashed = hash_password("correct horse battery staple")
    assert needs_rehash(hashed) is False
