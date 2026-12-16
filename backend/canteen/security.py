"""Cryptographic utilities for secure Collection PIN generation, storage, and verification."""

import base64
import secrets
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password


PIN_LENGTH = 6


@lru_cache(maxsize=2)
def _get_fernet(secret_material: str) -> Fernet:
    explicit_key = getattr(settings, "CANTEEN_PIN_ENCRYPTION_KEY", "")
    if explicit_key:
        return Fernet(explicit_key.encode("utf-8"))

    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=b"campusconnect-canteen-pin-salt-v1",
        info=b"collection-pin-encryption",
    )
    derived = hkdf.derive(secret_material.encode("utf-8"))
    return Fernet(base64.urlsafe_b64encode(derived))


def generate_collection_pin() -> str:
    """Generate a cryptographically random 6-digit collection PIN."""
    return "".join(secrets.choice("0123456789") for _ in range(PIN_LENGTH))


def hash_collection_pin(pin: str) -> str:
    """Hash a collection PIN using Django's salted password hasher."""
    return make_password(pin)


def verify_collection_pin_hash(pin: str, pin_hash: str) -> bool:
    """Constant-time verification of a PIN against its stored hash."""
    if not pin or not pin_hash:
        return False
    return check_password(pin.strip(), pin_hash)


def encrypt_collection_pin(pin: str) -> str:
    """Encrypt an active (uncollected) PIN for authenticated customer display."""
    fernet = _get_fernet(settings.SECRET_KEY)
    return fernet.encrypt(pin.encode("utf-8")).decode("utf-8")


def decrypt_collection_pin(token: str) -> str | None:
    """Decrypt an active PIN if present and valid; returns None once wiped."""
    if not token:
        return None
    fernet = _get_fernet(settings.SECRET_KEY)
    try:
        return fernet.decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        return None
