"""TOTP multi-factor authentication (Layer 3) for admin / BASR / ORIC roles.

Design (honest about the trade-offs):
- TOTP (RFC 6238, 6 digits, 30 s step, ±1 step window) via ``pyotp``.
- The TOTP secret is NEVER stored in plaintext. It is encrypted with
  Fernet (AES-128-CBC + HMAC) under a key taken from ``MFA_ENCRYPTION_KEY``
  when set (generate with ``python -c "from cryptography.fernet import
  Fernet; print(Fernet.generate_key().decode())"`` and store it in
  Render secret storage). When the env var is absent, the key is derived
  from ``JWT_SECRET_KEY`` (SHA-256) — the secret is still never plaintext
  at rest, but MFA secrets then share fate with the JWT secret: rotating
  the JWT secret invalidates every stored TOTP secret and every user
  must re-enrol. Production MUST set a dedicated ``MFA_ENCRYPTION_KEY``.
- Recovery codes: 8 one-time codes per enrolment, shown once at setup.
  Only SHA-256 hashes are stored; a used code is deleted (single-use).
- Enforcement is server-side: login for a user whose role is in
  ``MFA_ROLES`` and who has ``mfa_enabled`` requires a valid TOTP code
  (or an unused recovery code). The frontend only renders the prompt.
"""
from __future__ import annotations

import base64
import hashlib
import hmac as hmac_mod
import os
import secrets

import pyotp
from cryptography.fernet import Fernet, InvalidToken

# Roles for which MFA is required once enrolled (super_admin included).
MFA_ROLES = {"super_admin", "university_admin", "basr_director", "oric_admin"}

ISSUER_NAME = "GU ThesisTrack"


def _fernet() -> Fernet:
    raw = os.environ.get("MFA_ENCRYPTION_KEY", "").strip()
    if raw:
        # Must be a urlsafe-base64 32-byte Fernet key; raises ValueError
        # loudly at setup/verify time if misconfigured.
        return Fernet(raw.encode())
    # Fallback: derive from the JWT secret (documented above).
    jwt_secret = os.environ.get("JWT_SECRET_KEY", "dev-only-change-me-in-production")
    digest = hashlib.sha256(f"thesistrack-mfa-v1:{jwt_secret}".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def new_totp_secret() -> str:
    return pyotp.random_base32()


def provisioning_uri(secret: str, email: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name=ISSUER_NAME)


def encrypt_secret(secret: str) -> str:
    return _fernet().encrypt(secret.encode()).decode()


def decrypt_secret(encrypted: str) -> str:
    try:
        return _fernet().decrypt(encrypted.encode()).decode()
    except (InvalidToken, ValueError) as exc:
        raise ValueError("Stored MFA secret cannot be decrypted (key rotated or misconfigured).") from exc


def verify_totp(secret: str, code: str, valid_window: int = 1) -> bool:
    """Verify a 6-digit TOTP code, allowing ±``valid_window`` steps of clock skew."""
    if not code or not code.isdigit():
        return False
    try:
        return pyotp.TOTP(secret).verify(code.strip(), valid_window=valid_window)
    except Exception:
        return False


def generate_recovery_codes(count: int = 8) -> list[str]:
    """Human-typable one-time codes, e.g. 'K7Q2-9X4M'."""
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I confusion
    codes = []
    for _ in range(count):
        codes.append("-".join("".join(secrets.choice(alphabet) for _ in range(4)) for _ in range(2)))
    return codes


def hash_recovery_code(code: str) -> str:
    normalised = code.strip().upper().replace("-", "").replace(" ", "")
    return hashlib.sha256(normalised.encode()).hexdigest()


def recovery_code_matches(code: str, stored_hashes: list[str]) -> bool:
    digest = hash_recovery_code(code)
    return any(hmac_mod.compare_digest(digest, h) for h in stored_hashes)
