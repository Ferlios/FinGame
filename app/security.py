"""Хеширование паролей средствами стандартной библиотеки."""
from __future__ import annotations

import hashlib
import hmac
import secrets

_ITERATIONS = 210_000


def hash_password(password: str) -> str:
    """Возвращает строку вида ``pbkdf2_sha256$итерации$соль$хеш``."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), _ITERATIONS
    )
    return f"pbkdf2_sha256${_ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """Сравнивает пароль с сохранённым хешем за постоянное время."""
    try:
        algorithm, iterations, salt, expected = stored.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), int(iterations)
        )
        return hmac.compare_digest(digest.hex(), expected)
    except (ValueError, TypeError):
        return False
