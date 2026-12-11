"""Strong-password policy (Layer 3).

Enforced at registration / admin user creation / password change.
Rules: minimum 12 characters, at least one upper-case, one lower-case,
one digit and one non-alphanumeric character, at most 72 bytes (bcrypt
limit), and rejection of common / breached-pattern passwords via a small
denylist. The denylist is a first line of defence only — it does not
replace a breached-password lookup (e.g. Have I Been Pwned k-anonymity),
which needs a network call and is NOT wired in yet (see
docs/SECURITY_CHECKLIST.md).
"""
from __future__ import annotations

import re

MIN_LENGTH = 12
MAX_BYTES = 72

# Common passwords / breached patterns (small denylist; checked
# case-insensitively: an exact match, or the banned word with only a
# few trailing digits/symbols of padding, is rejected).
COMMON_PASSWORDS = {
    "password", "password1", "password123", "passw0rd", "letmein",
    "welcome", "welcome1", "welcome123", "changeme", "admin", "admin123",
    "administrator", "qwerty", "qwerty123", "123456", "12345678",
    "123456789", "1234567890", "123123", "111111", "abc123", "iloveyou",
    "monkey", "dragon", "football", "sunshine", "master", "shadow",
    "superman", "michael", "demo", "demo123", "demo1234", "guest",
    "test", "test123", "thesistrack", "ghazi", "university",
}

_SPECIAL = re.compile(r"[^A-Za-z0-9]")


def validate_password_strength(password: str) -> None:
    """Raise ValueError with a user-facing reason when the password is weak."""
    if not isinstance(password, str) or not password:
        raise ValueError("Password is required.")
    if len(password) < MIN_LENGTH:
        raise ValueError(f"Password must be at least {MIN_LENGTH} characters long.")
    if len(password.encode("utf-8")) > MAX_BYTES:
        raise ValueError("Password must be at most 72 bytes (bcrypt limit).")
    lowered = password.lower()
    for banned in COMMON_PASSWORDS:
        # Exact match, or the banned word with only trivial padding
        # (a few trailing digits/symbols, e.g. "password123"). A long
        # password that merely CONTAINS a common word (e.g. a passphrase
        # with "passw0rd" inside 20 mixed characters) is NOT rejected —
        # a pure substring rule would reject strong passwords.
        if lowered == banned:
            raise ValueError("Password is too common — choose a less predictable password.")
        if banned in lowered and len(password) <= len(banned) + 4:
            raise ValueError("Password is too common — choose a less predictable password.")
    if not re.search(r"[A-Z]", password):
        raise ValueError("Password must contain at least one upper-case letter.")
    if not re.search(r"[a-z]", password):
        raise ValueError("Password must contain at least one lower-case letter.")
    if not re.search(r"[0-9]", password):
        raise ValueError("Password must contain at least one digit.")
    if not _SPECIAL.search(password):
        raise ValueError("Password must contain at least one special character (e.g. ! @ # $).")
