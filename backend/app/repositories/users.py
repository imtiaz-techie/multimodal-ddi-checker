"""Data access for users (keeps SQL out of the route functions)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.security import hash_password
from backend.app.models import Patient, User


def get_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.strip().lower()))


def create_user(db: Session, email: str, password: str, full_name: str) -> User:
    """Create the account plus a 'self' health profile for the account holder."""
    user = User(email=email.strip().lower(), password_hash=hash_password(password), full_name=full_name)
    db.add(user)
    db.flush()
    db.add(Patient(owner_id=user.id, full_name=full_name, relationship_to_owner="self"))
    db.commit()
    db.refresh(user)
    return user
