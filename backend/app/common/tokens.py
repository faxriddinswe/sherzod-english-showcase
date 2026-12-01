import hashlib
import hmac
import secrets

# 24 random bytes -> exactly 32 URL-safe base64 characters without padding. Fits Telegram's
# /start parameter (<= 64 chars, [A-Za-z0-9_-]) together with the "app_"/"join_" prefix.
URL_TOKEN_BYTES = 24
REFRESH_TOKEN_BYTES = 32  # 256 bits


def generate_url_token(nbytes: int = URL_TOKEN_BYTES) -> str:
    return secrets.token_urlsafe(nbytes)


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(REFRESH_TOKEN_BYTES)


def generate_numeric_code(digits: int = 6) -> str:
    return f"{secrets.randbelow(10**digits):0{digits}d}"


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def hmac_sha256_hex(key: bytes, value: str) -> str:
    return hmac.new(key, value.encode(), hashlib.sha256).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


def is_valid_start_token(token: str) -> bool:
    """Accept only tokens we could have generated (length and alphabet)."""
    if len(token) != 32:
        return False
    return all(c.isascii() and (c.isalnum() or c in "_-") for c in token)
