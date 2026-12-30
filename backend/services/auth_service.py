"""
Authentication, Clinic PIN verification, consent, and RBAC helpers (Step 4).
Uses salted SHA-256 hashing (stdlib) + PyJWT for stateless staff tokens.
"""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from typing import Callable, List, Optional
from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session
from config import get_jwt_secret
from database import get_db
import models

try:
    import jwt  # type: ignore

    HAS_JWT = True
except ImportError:
    HAS_JWT = False


def hash_secret(plain: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", plain.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    return f"{salt}${digest}"


def verify_secret(plain: str, stored_hash: Optional[str]) -> bool:
    if not stored_hash or "$" not in stored_hash:
        return False
    salt, expected = stored_hash.split("$", 1)
    actual = hashlib.pbkdf2_hmac("sha256", plain.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    return hmac.compare_digest(actual, expected)


def create_access_token(user_id: int, role: str, email: Optional[str] = None, expires_hours: int = 12) -> str:
    if not HAS_JWT:
        raise RuntimeError("PyJWT is not installed. Run pip install pyjwt.")
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "role": role,
        "email": email,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=expires_hours)).timestamp()),
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm="HS256")


def decode_access_token(token: str) -> dict:
    if not HAS_JWT:
        raise HTTPException(status_code=503, detail="JWT support unavailable.")
    try:
        return jwt.decode(token, get_jwt_secret(), algorithms=["HS256"])
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired staff authentication token.")


def get_current_staff(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> models.Patient:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Authentication required. Provide Bearer token from /api/auth/login.")
    token = authorization.split(" ", 1)[1].strip()
    claims = decode_access_token(token)
    user_id = int(claims["sub"])
    user = db.query(models.Patient).filter(models.Patient.id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="Authenticated user not found.")
    return user


def require_roles(allowed_roles: List[str]) -> Callable:
    def _dep(user: models.Patient = Depends(get_current_staff)) -> models.Patient:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail=f"Forbidden: role '{user.role}' is not permitted. Required: {', '.join(allowed_roles)}.",
            )
        return user

    return _dep
