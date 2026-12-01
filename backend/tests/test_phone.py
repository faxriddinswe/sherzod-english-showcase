"""Phone normalisation (default region UZ) and masking."""

import pytest

from app.common.phone import format_phone, mask_phone, normalize_phone, try_normalize_phone
from app.core.errors import PhoneInvalidError


@pytest.mark.parametrize(
    "raw",
    ["+998901234567", "998901234567", "+998 90 123 45 67", "90 123-45-67", "901234567"],
)
def test_normalises_to_e164(raw: str) -> None:
    assert normalize_phone(raw) == "+998901234567"


@pytest.mark.parametrize("raw", ["", "   ", "abc", "+99890123", "1" * 40])
def test_invalid_numbers_raise(raw: str) -> None:
    with pytest.raises(PhoneInvalidError):
        normalize_phone(raw)


def test_try_normalize_returns_none_instead_of_raising() -> None:
    assert try_normalize_phone("nonsense") is None
    assert try_normalize_phone(None) is None


def test_mask_and_format() -> None:
    assert mask_phone("+998901234567") == "+998 90 *** ** 67"
    assert mask_phone(None) == ""
    assert format_phone("+998901234567") == "+998 90 123 45 67"
