"""The operator's second proof: a code from an authenticator app (FR-331).

The app and the server share a secret, and both make a new code from it every 30 seconds (RFC 6238).
The secret is only in the server's settings and the operator's password manager.
"""

import base64
import hashlib
import hmac
import secrets
import time

STEP = 30  # seconds
DIGITS = 6


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode()


def code_at(secret: str, when: float) -> str:
    return _code(secret, int(when) // STEP)


def _code(secret: str, step: int) -> str:
    key = base64.b32decode(secret.replace(" ", "").upper())
    digest = hmac.new(key, step.to_bytes(8), hashlib.sha1).digest()
    start = digest[-1] & 15
    number = int.from_bytes(digest[start : start + 4]) & 0x7FFFFFFF
    return str(number % 10**DIGITS).zfill(DIGITS)


def step_of(secret: str, given: str) -> int | None:
    """Which half minute a code belongs to. The clocks may differ by one."""
    now = int(time.time()) // STEP
    for step in (now, now - 1, now + 1):
        if hmac.compare_digest(_code(secret, step).encode(), given.encode()):
            return step
    return None
