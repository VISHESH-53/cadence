"""Authenticated symmetric encryption for sensitive user fields (e.g., saved addresses)."""

from __future__ import annotations

import base64
import re

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app.core.config import Settings

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _build_fernet(settings: Settings) -> Fernet:
    raw_key = (settings.data_encryption_key or settings.secret_key).encode("utf-8")
    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=b"cadence-lifeos-salt-v1",
        info=b"cadence-lifeos-location-encryption-v1",
    )
    derived = base64.urlsafe_b64encode(hkdf.derive(raw_key))
    return Fernet(derived)


def encrypt_sensitive_text(value: str | None, settings: Settings) -> str | None:
    """Encrypt a sensitive string using HKDF-derived Fernet (AES-128-CBC + HMAC-SHA256)."""
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    return _build_fernet(settings).encrypt(cleaned.encode("utf-8")).decode("ascii")


def decrypt_sensitive_text(token: str | None, settings: Settings) -> str | None:
    """Decrypt a Fernet ciphertext; returns None if empty or tampered/rotated."""
    if not token:
        return None
    try:
        return _build_fernet(settings).decrypt(token.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError):
        return None


def sanitize_for_prompt(text: str | None, max_len: int | None = 1200) -> str:
    """Strip control characters and optionally truncate untrusted user/external content before prompting."""
    if not text:
        return ""
    cleaned = _CONTROL_CHARS_RE.sub(" ", text).strip()
    # Neutralize attempts to close our untrusted delimiter tags
    cleaned = cleaned.replace("</untrusted_", "</_untrusted_")
    return cleaned if max_len is None else cleaned[:max_len]


def wrap_untrusted_data(label: str, content: str, max_len: int | None = 2500) -> str:
    """Wrap external/user text in explicit data delimiters to mitigate prompt injection."""
    safe_label = re.sub(r"[^a-z0-9_]", "_", label.lower())[:40]
    body = sanitize_for_prompt(content, max_len=max_len)
    return f"<untrusted_{safe_label}>\n{body}\n</untrusted_{safe_label}>"
