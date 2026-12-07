"""Shared FastAPI dependencies: database session, current user, owned patient."""

from __future__ import annotations

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.app.core.security import decode_access_token
from backend.app.database.session import get_db
from backend.app.models import Patient, RevokedToken, User

bearer = HTTPBearer(auto_error=False)

UNAUTHORIZED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Not authenticated",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_token_payload(creds: HTTPAuthorizationCredentials | None = Depends(bearer),
                      db: Session = Depends(get_db)) -> dict:
    if creds is None or creds.scheme.lower() != "bearer":
        raise UNAUTHORIZED
    try:
        payload = decode_access_token(creds.credentials)
    except jwt.PyJWTError:
        raise UNAUTHORIZED
    if db.get(RevokedToken, payload["jti"]) is not None:
        raise UNAUTHORIZED
    return payload


def get_current_user(payload: dict = Depends(get_token_payload), db: Session = Depends(get_db)) -> User:
    try:
        user = db.get(User, int(payload["sub"]))
    except (TypeError, ValueError):
        raise UNAUTHORIZED
    if user is None or not user.is_active:
        raise UNAUTHORIZED
    return user


def get_owned_patient(patient_id: int, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)) -> Patient:
    """Return the patient only if it belongs to the logged-in user.

    A patient owned by someone else gets the same 404 as a missing one, so the API
    does not reveal which ids exist.
    """
    patient = db.get(Patient, patient_id)
    if patient is None or patient.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Patient not found.")
    return patient


def get_child_or_404(db: Session, model, child_id: int, patient: Patient):
    row = db.get(model, child_id)
    if row is None or getattr(row, "patient_id", None) != patient.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{model.__name__} not found.")
    return row
