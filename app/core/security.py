"""Password hashing and JWT."""
import hashlib
from datetime import datetime, timezone, timedelta
from uuid import UUID

import bcrypt
from jose import JWTError, jwt

from app.config import settings

# Bcrypt accepts max 72 bytes; pre-hash longer passwords with SHA-256
BCRYPT_MAX_BYTES = 72


def _prepare_for_bcrypt(password: str) -> bytes:
    p = password.encode("utf-8")
    if len(p) <= BCRYPT_MAX_BYTES:
        return p
    return hashlib.sha256(p).hexdigest().encode("utf-8")


def hash_password(password: str) -> str:
    prepared = _prepare_for_bcrypt(password)
    return bcrypt.hashpw(prepared, bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    prepared = _prepare_for_bcrypt(plain)
    return bcrypt.checkpw(prepared, hashed.encode("utf-8"))


def create_access_token(sub: str | UUID) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    to_encode = {"sub": str(sub), "exp": expire}
    return jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)


def decode_access_token(token: str) -> str | None:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        return payload.get("sub")
    except JWTError:
        return None
