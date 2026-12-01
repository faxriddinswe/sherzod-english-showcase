"""Phone numbers: E.164 normalisation (default region UZ) and masking for logs/UI."""

import phonenumbers

from app.core.errors import PhoneInvalidError

DEFAULT_REGION = "UZ"


def normalize_phone(raw: str) -> str:
    """Return the E.164 form or raise ``PhoneInvalidError``.

    Telegram sometimes sends contacts without the leading ``+`` (``998901234567``), so a bare
    number that already starts with a country code is retried with ``+``.
    """
    value = raw.strip()
    if not value or len(value) > 32:
        raise PhoneInvalidError()
    candidates = [value]
    digits = "".join(ch for ch in value if ch.isdigit())
    if not value.startswith("+") and len(digits) > 9:
        candidates.insert(0, f"+{digits}")
    for candidate in candidates:
        try:
            parsed = phonenumbers.parse(candidate, DEFAULT_REGION)
        except phonenumbers.NumberParseException:
            continue
        if phonenumbers.is_valid_number(parsed):
            return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    raise PhoneInvalidError()


def try_normalize_phone(raw: str | None) -> str | None:
    if raw is None:
        return None
    try:
        return normalize_phone(raw)
    except PhoneInvalidError:
        return None


def mask_phone(phone: str | None) -> str:
    """``+998901234567`` -> ``+998 90 *** ** 67``."""
    if not phone:
        return ""
    digits = phone.lstrip("+")
    if phone.startswith("+998") and len(digits) == 12:
        return f"+998 {digits[3:5]} *** ** {digits[-2:]}"
    if len(digits) <= 4:
        return "***"
    return f"+{digits[:3]} *** {digits[-2:]}"


def format_phone(phone: str) -> str:
    """Human readable international format (``+998 90 123 45 67``)."""
    try:
        parsed = phonenumbers.parse(phone, DEFAULT_REGION)
    except phonenumbers.NumberParseException:
        return phone
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.INTERNATIONAL)
