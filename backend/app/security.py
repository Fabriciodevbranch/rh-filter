"""Symmetric encryption helper for storing optional API keys safely at rest."""

from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from app.config import settings

_cached_fernet: Fernet | None = None


def _derive_fernet_key(raw_secret: str) -> bytes:
    """Normalize either a valid Fernet key or an arbitrary passphrase into a 32-byte urlsafe key."""
    raw_bytes = raw_secret.strip().encode("utf-8")
    try:
        Fernet(raw_bytes)
        return raw_bytes
    except Exception:
        digest = hashlib.sha256(raw_bytes).digest()
        return base64.urlsafe_b64encode(digest)


def get_fernet(data_dir: str | None = None, secret_override: str | None = None) -> Fernet:
    global _cached_fernet
    if secret_override:
        return Fernet(_derive_fernet_key(secret_override))

    if _cached_fernet is not None and data_dir is None:
        return _cached_fernet

    env_secret = settings.rh_filter_secret_key.strip()
    if env_secret:
        fernet = Fernet(_derive_fernet_key(env_secret))
        if data_dir is None:
            _cached_fernet = fernet
        return fernet

    target_dir = Path(data_dir or settings.data_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    key_path = target_dir / ".secret.key"

    if key_path.exists():
        key = key_path.read_bytes().strip()
    else:
        key = Fernet.generate_key()
        key_path.write_bytes(key)
        try:
            os.chmod(key_path, 0o600)
        except OSError:
            pass

    fernet = Fernet(key)
    if data_dir is None:
        _cached_fernet = fernet
    return fernet


def encrypt_secret(plaintext: str, fernet: Fernet | None = None) -> str:
    if not plaintext:
        return ""
    f = fernet or get_fernet()
    return f.encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str | None, fernet: Fernet | None = None) -> str:
    if not ciphertext:
        return ""
    f = fernet or get_fernet()
    try:
        return f.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError):
        return ""


def encrypt_json(payload: dict[str, Any], fernet: Fernet | None = None) -> str:
    return encrypt_secret(json.dumps(payload), fernet=fernet)


def decrypt_json(ciphertext: str | None, fernet: Fernet | None = None) -> dict[str, Any]:
    raw = decrypt_secret(ciphertext, fernet=fernet)
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


def mask_secret(secret: str | None) -> str:
    if not secret:
        return ""
    cleaned = secret.strip()
    if len(cleaned) <= 6:
        return "••••••"
    return f"••••{cleaned[-4:]}"
