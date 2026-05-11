"""Argon2id password hashing helpers."""

from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHash, VerificationError, VerifyMismatchError

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id with library defaults."""
    return _hasher.hash(password)


def verify_password(stored_hash: str, password: str) -> bool:
    """Verify a password against an encoded Argon2 hash.

    Returns ``False`` for any verification failure (mismatch, malformed
    hash, or generic verification error) without leaking which one.
    """
    try:
        return _hasher.verify(stored_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHash):
        return False


def needs_rehash(stored_hash: str) -> bool:
    """Return ``True`` if ``stored_hash`` was produced with stale parameters."""
    return _hasher.check_needs_rehash(stored_hash)
