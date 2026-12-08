"""Masking of personal data before anything is sent to a model."""

from __future__ import annotations

import re
from typing import Any

NAME_TOKEN = "[이름]"
EMAIL_TOKEN = "[이메일]"
PHONE_TOKEN = "[전화번호]"

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# Korean mobile/landline numbers: 010-1234-5678, 01012345678, +82 10 1234 5678, 02-123-4567
PHONE = re.compile(
    r"(?<![\d])(?:\+82[-.\s]?|0)\d{1,2}[-.\s)]?\d{3,4}[-.\s]?\d{4}(?![\d])"
)


def mask(text: str, names: list[str] | None = None) -> str:
    """Replace emails, phone numbers and the given names with tokens."""
    text = EMAIL.sub(EMAIL_TOKEN, text)
    text = PHONE.sub(PHONE_TOKEN, text)
    for name in sorted({n.strip() for n in names or [] if n and n.strip()}, key=len, reverse=True):
        text = text.replace(name, NAME_TOKEN)
    return text


def profile_names(profile: dict[str, Any]) -> list[str]:
    name = profile.get("name")
    return [str(name)] if name else []


def mask_value(value: Any, names: list[str]) -> Any:
    if isinstance(value, str):
        return mask(value, names)
    if isinstance(value, list):
        return [mask_value(v, names) for v in value]
    if isinstance(value, dict):
        return {k: mask_value(v, names) for k, v in value.items()}
    return value


def mask_profile(profile: dict[str, Any]) -> dict[str, Any]:
    """Masked deep copy of the profile; the name field itself is replaced."""
    names = profile_names(profile)
    masked = mask_value(profile, names)
    if "name" in masked:
        masked["name"] = NAME_TOKEN
    return masked
