"""Registration, login, logout and current-user endpoints."""

from __future__ import annotations

import secrets
import threading
import time
from collections import defaultdict, deque
from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, get_token_payload
from backend.app.core.config import get_settings
from backend.app.core.security import create_access_token, hash_password, verify_password
from backend.app.database.session import get_db
from backend.app.models import RevokedToken, User
from backend.app.repositories import users as users_repo
from backend.app.schemas import LoginIn, RegisterIn, TokenOut, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Simple in-memory brute-force protection: 5 failed logins per email+IP per 5 minutes.
_FAILED: dict[str, deque] = defaultdict(deque)
_LOCK = threading.Lock()
MAX_FAILURES, WINDOW_SECONDS = 5, 300
@lru_cache
def _dummy_hash() -> str:
    """A real bcrypt hash, so a login for an unknown email takes as long as a wrong password
    (prevents discovering registered emails by timing)."""
    return hash_password(secrets.token_urlsafe(16))


def _key(request: Request, email: str) -> str:
    host = request.client.host if request.client else "unknown"
    return f"{host}|{email.lower()}"


def _check_rate(key: str) -> None:
    now = time.monotonic()
    with _LOCK:
        q = _FAILED[key]
        while q and now - q[0] > WINDOW_SECONDS:
            q.popleft()
        if len(q) >= MAX_FAILURES:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                                "Too many failed login attempts. Try again in a few minutes.")


def _record_failure(key: str) -> None:
    with _LOCK:
        _FAILED[key].append(time.monotonic())


def _login(request: Request, db: Session, email: str, password: str) -> TokenOut:
    key = _key(request, email)
    _check_rate(key)
    user = users_repo.get_by_email(db, email)
    valid = verify_password(password, user.password_hash if user else _dummy_hash())
    if not user or not valid or not user.is_active:
        _record_failure(key)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password.")
    with _LOCK:
        _FAILED.pop(key, None)
    token, _, _ = create_access_token(user.id)
    return TokenOut(access_token=token, expires_in=get_settings().access_token_expire_minutes * 60)


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterIn, db: Session = Depends(get_db)) -> User:
    if users_repo.get_by_email(db, payload.email):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.")
    return users_repo.create_user(db, payload.email, payload.password, payload.full_name)


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, request: Request, db: Session = Depends(get_db)) -> TokenOut:
    return _login(request, db, payload.email, payload.password)


@router.post("/token", response_model=TokenOut, include_in_schema=True,
             summary="OAuth2 form login (used by the Swagger 'Authorize' button)")
def token(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)) -> TokenOut:
    return _login(request, db, form.username, form.password)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(payload: dict = Depends(get_token_payload), db: Session = Depends(get_db)) -> None:
    from datetime import datetime, timezone

    db.merge(RevokedToken(jti=payload["jti"],
                          expires_at=datetime.fromtimestamp(payload["exp"], tz=timezone.utc)))
    db.commit()


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> User:
    return user
