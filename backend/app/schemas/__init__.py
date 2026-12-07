"""Request / response schemas (input validation lives here)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from backend.app.core.security import BCRYPT_MAX_BYTES


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def _strip(v):
    return v.strip() if isinstance(v, str) else v


# ------------------------------------------------------------------ auth
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=200)

    @field_validator("full_name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Name is required")
        return v

    @field_validator("password")
    @classmethod
    def _password(cls, v: str) -> str:
        if len(v.encode("utf-8")) > BCRYPT_MAX_BYTES:
            raise ValueError(f"Password must be at most {BCRYPT_MAX_BYTES} bytes")
        if v.isdigit() or v.isalpha():
            raise ValueError("Password must contain both letters and numbers/symbols")
        return v


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UserOut(ORM):
    id: int
    email: str
    full_name: str
    created_at: datetime


# -------------------------------------------------------------- patients
Relationship = Literal["self", "spouse", "child", "parent", "sibling", "other"]


class PatientIn(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    relationship_to_owner: Relationship = "other"
    date_of_birth: date | None = None
    sex: Literal["female", "male", "other", "unspecified"] | None = None
    notes: str | None = Field(None, max_length=2000)

    _s = field_validator("full_name", "notes")(_strip)

    @field_validator("date_of_birth")
    @classmethod
    def _dob(cls, v: date | None) -> date | None:
        if v and v > date.today():
            raise ValueError("Date of birth cannot be in the future")
        return v


class PatientUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=1, max_length=200)
    relationship_to_owner: Relationship | None = None
    date_of_birth: date | None = None
    sex: Literal["female", "male", "other", "unspecified"] | None = None
    notes: str | None = Field(None, max_length=2000)


class PatientOut(ORM):
    id: int
    full_name: str
    relationship_to_owner: str
    date_of_birth: date | None
    sex: str | None
    notes: str | None
    created_at: datetime


class AllergyIn(BaseModel):
    substance: str = Field(min_length=2, max_length=200)
    reaction: str | None = Field(None, max_length=300)
    severity: Literal["mild", "moderate", "severe", "unknown"] | None = None

    _s = field_validator("substance", "reaction")(_strip)


class AllergyOut(ORM):
    id: int
    substance: str
    reaction: str | None
    severity: str | None
    recorded_at: datetime


class ConditionIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    status: Literal["active", "resolved"] = "active"
    diagnosed_on: date | None = None
    notes: str | None = Field(None, max_length=2000)

    _s = field_validator("name", "notes")(_strip)


class ConditionUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=200)
    status: Literal["active", "resolved"] | None = None
    diagnosed_on: date | None = None
    notes: str | None = Field(None, max_length=2000)


class ConditionOut(ORM):
    id: int
    name: str
    status: str
    diagnosed_on: date | None
    notes: str | None
    recorded_at: datetime


class MedicationIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    strength: str | None = Field(None, max_length=100)
    dosage_form: str | None = Field(None, max_length=100)
    dose: str | None = Field(None, max_length=100)
    frequency: str | None = Field(None, max_length=100)
    duration: str | None = Field(None, max_length=100)
    start_date: date | None = None
    end_date: date | None = None

    _s = field_validator("name", "strength", "dosage_form", "dose", "frequency", "duration")(_strip)


class MedicationUpdate(BaseModel):
    dose: str | None = Field(None, max_length=100)
    frequency: str | None = Field(None, max_length=100)
    duration: str | None = Field(None, max_length=100)
    status: Literal["active", "stopped"] | None = None
    start_date: date | None = None
    end_date: date | None = None


class MedicationOut(ORM):
    id: int
    name: str
    brand: str | None
    generic: str | None
    strength: str | None
    dosage_form: str | None
    dose: str | None
    frequency: str | None
    duration: str | None
    status: str
    match_status: str | None
    start_date: date | None
    end_date: date | None
    source: str
    prescription_id: int | None
    created_at: datetime


class MedicalReportOut(ORM):
    id: int
    title: str
    report_date: date | None
    original_filename: str
    mime_type: str
    file_size: int
    notes: str | None
    created_at: datetime


# ---------------------------------------------------------- prescriptions
class PrescriptionTextIn(BaseModel):
    text: str = Field(min_length=2, max_length=10000)
    prescriber: str | None = Field(None, max_length=200)
    issued_on: date | None = None


class PrescriptionItemOut(ORM):
    id: int
    position: int
    raw_line: str
    kind: str
    medicine_query: str
    strength: str | None
    dosage_form: str | None
    dose: str | None
    frequency: str | None
    duration: str | None
    instructions: str | None
    confidence: float
    ocr_confidence: float | None
    needs_review: bool
    match_status: str | None
    resolved_brand: str | None
    resolved_generic: str | None
    reasons: list
    candidates: list
    confirmed: bool
    excluded: bool


class PrescriptionOut(ORM):
    id: int
    status: str
    input_type: str
    original_filename: str | None
    mime_type: str | None
    ocr_engine: str | None
    raw_text: str | None
    prescriber: str | None
    issued_on: date | None
    error: str | None
    created_at: datetime
    confirmed_at: datetime | None
    items: list[PrescriptionItemOut] = []


class PrescriptionItemUpdate(BaseModel):
    id: int | None = None                  # None = add a new item
    medicine_query: str | None = Field(None, max_length=200)
    strength: str | None = Field(None, max_length=100)
    dosage_form: str | None = Field(None, max_length=100)
    dose: str | None = Field(None, max_length=100)
    frequency: str | None = Field(None, max_length=100)
    duration: str | None = Field(None, max_length=100)
    instructions: str | None = Field(None, max_length=200)
    confirmed: bool | None = None
    excluded: bool | None = None


class PrescriptionReviewIn(BaseModel):
    items: list[PrescriptionItemUpdate] = Field(default_factory=list, max_length=50)


# ---------------------------------------------------------------- safety
class SafetyCheckIn(BaseModel):
    include_active_medications: bool = True
    prescription_id: int | None = None
    extra_medicines: list[str] = Field(default_factory=list, max_length=30)
    explain: bool = True

    @field_validator("extra_medicines")
    @classmethod
    def _clean(cls, v: list[str]) -> list[str]:
        out = []
        for item in v:
            item = (item or "").strip()
            if len(item) > 200:
                raise ValueError("Medicine names must be at most 200 characters")
            if item:
                out.append(item)
        return out


class SafetyCheckSummary(ORM):
    id: int
    overall_status: str
    medicines: list
    created_at: datetime


class RagQueryIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    ingredients: list[str] = Field(default_factory=list, max_length=6)
