"""Passwords (scrypt, stdlib), session tokens (JWT, HS256, httpOnly cookie) and API keys (sha256 at rest)."""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import hmac
import secrets

import jwt

from app.config import settings

COOKIE = "pip_session"
_N, _R, _P = 2 ** 14, 8, 1


def hash_password(pw: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(pw.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    return f"scrypt${_N}${_R}${_P}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def verify_password(pw: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, dk = stored.split("$")
        got = hashlib.scrypt(pw.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p), dklen=32)
        return hmac.compare_digest(got, base64.b64decode(dk))
    except (ValueError, TypeError):
        return False


def make_token(user_id: int, org_id: int | None) -> str:
    s = settings()
    now = dt.datetime.now(dt.timezone.utc)
    return jwt.encode({"sub": str(user_id), "org": org_id, "iat": now, "exp": now + dt.timedelta(minutes=s.jwt_ttl_minutes)},
                      s.secret(), algorithm="HS256")


def read_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings().secret(), algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


def new_api_key() -> tuple[str, str, str]:
    """Returns (full key shown once, prefix, sha256 hash stored)."""
    prefix = secrets.token_hex(4)
    secret = secrets.token_urlsafe(32)
    full = f"pip_{prefix}_{secret}"
    return full, prefix, hashlib.sha256(full.encode()).hexdigest()


def hash_api_key(full: str) -> str:
    return hashlib.sha256(full.encode()).hexdigest()
