
from datetime import timedelta

import jwt

from app.core.config import settings
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
)


def test_password_hashing():
    password = "KnowlexSecurePassword123!"

    hashed = hash_password(password)

    assert hashed != password
    assert verify_password(password, hashed)


def test_wrong_password_rejected():
    hashed = hash_password("CorrectPassword123!")

    assert not verify_password(
        "WrongPassword123!",
        hashed,
    )


def test_access_token_creation():
    token = create_access_token("1")

    assert isinstance(token, str)
    assert len(token) > 0


def test_access_token_decoding():
    token = create_access_token("123")

    payload = decode_access_token(token)

    assert payload["sub"] == "123"
    assert "exp" in payload
    assert "iat" in payload


def test_expired_token_rejected():
    token = create_access_token(
        "123",
        expires_delta=timedelta(seconds=-1),
    )

    try:
        decode_access_token(token)
        assert False, "Expired token should have been rejected"
    except jwt.ExpiredSignatureError:
        pass
