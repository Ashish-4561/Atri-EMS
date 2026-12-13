from __future__ import annotations

from datetime import timedelta

from jwt import InvalidTokenError
import pytest

from app.core.config import Settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)


def test_argon2_password_hashing_and_verification() -> None:
    raw = "JewelleryOps@2026"
    hashed = hash_password(raw)

    assert hashed.startswith("$argon2")
    assert hashed != raw
    assert verify_password(raw, hashed) is True
    assert verify_password("WrongPassword", hashed) is False
    assert verify_password(raw, "not-a-valid-hash") is False


def test_jwt_access_token_roundtrip(test_settings: Settings) -> None:
    token, expires_in = create_access_token(
        subject="user-123",
        role_code="super_admin",
        settings=test_settings,
    )
    assert expires_in == 15 * 60

    payload = decode_access_token(token, test_settings)
    assert payload["sub"] == "user-123"
    assert payload["role"] == "super_admin"
    assert payload["type"] == "access"


def test_jwt_expired_token_rejected(test_settings: Settings) -> None:
    token, _ = create_access_token(
        subject="user-123",
        role_code="employee",
        settings=test_settings,
        expires_delta=timedelta(seconds=-5),
    )

    with pytest.raises(InvalidTokenError):
        decode_access_token(token, test_settings)


def test_refresh_token_hashing_is_deterministic() -> None:
    token = generate_refresh_token()
    assert len(token) >= 40
    assert hash_refresh_token(token) == hash_refresh_token(token)
    assert hash_refresh_token(token) != token
