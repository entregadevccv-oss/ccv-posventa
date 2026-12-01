"""
tests/unit/test_core_security.py

WHY: Verifica que hash y verificación de passwords, creación y
      decodificación de JWT tokens funcionan correctamente.
"""

from __future__ import annotations

from src.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_hash_and_verify_password():
    password = "secure-password-123"
    hashed = hash_password(password)
    assert hashed != password
    assert verify_password(password, hashed) is True
    assert verify_password("wrong-password", hashed) is False


def test_create_and_decode_access_token():
    data = {"sub": "user-123", "role": "admin"}
    token = create_access_token(data)
    assert token is not None
    assert isinstance(token, str)
    payload = decode_access_token(token)
    assert payload is not None
    assert payload["sub"] == "user-123"
    assert payload["role"] == "admin"
    assert "exp" in payload
    assert "iat" in payload


def test_decode_invalid_token_returns_none():
    result = decode_access_token("not-a-valid-token")
    assert result is None
