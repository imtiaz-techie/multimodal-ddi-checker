"""Patient profiles (self + family) and their health records."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_child_or_404, get_current_user, get_owned_patient
from backend.app.database.session import get_db
from backend.app.models import Allergy, Condition, MedicalReport, Medication, Patient, User
from backend.app.schemas import (AllergyIn, AllergyOut, ConditionIn, ConditionOut, ConditionUpdate,
                                 MedicalReportOut, MedicationIn, MedicationOut, MedicationUpdate,
                                 PatientIn, PatientOut, PatientUpdate)
from backend.app.services import storage
from backend.app.services.engine import get_core

router = APIRouter(prefix="/api/patients", tags=["patients & health records"])


# ------------------------------------------------------------------ patients
@router.get("", response_model=list[PatientOut])
def list_patients(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Patient).where(Patient.owner_id == user.id).order_by(Patient.id)).all()


@router.post("", response_model=PatientOut, status_code=status.HTTP_201_CREATED)
def create_patient(payload: PatientIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    patient = Patient(owner_id=user.id, **payload.model_dump())
    db.add(patient)
    db.commit()
    db.refresh(patient)
    return patient


@router.get("/{patient_id}", response_model=PatientOut)
def get_patient(patient: Patient = Depends(get_owned_patient)):
    return patient


@router.patch("/{patient_id}", response_model=PatientOut)
def update_patient(payload: PatientUpdate, patient: Patient = Depends(get_owned_patient),
                   db: Session = Depends(get_db)):
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(patient, key, value)
    db.commit()
    db.refresh(patient)
    return patient


@router.delete("/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_patient(patient: Patient = Depends(get_owned_patient), db: Session = Depends(get_db)):
    if patient.relationship_to_owner == "self":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Your own profile cannot be deleted.")
    for rx in patient.prescriptions:
        storage.delete_stored(rx.stored_filename)
    for rep in patient.reports:
        storage.delete_stored(rep.stored_filename)
    db.delete(patient)
    db.commit()


# ----------------------------------------------------------------- allergies
@router.get("/{patient_id}/allergies", response_model=list[AllergyOut])
def list_allergies(patient: Patient = Depends(get_owned_patient), db: Session = Depends(get_db)):
    return db.scalars(select(Allergy).where(Allergy.patient_id == patient.id).order_by(Allergy.id)).all()


@router.post("/{patient_id}/allergies", response_model=AllergyOut, status_code=status.HTTP_201_CREATED)
def add_allergy(payload: AllergyIn, patient: Patient = Depends(get_owned_patient), db: Session = Depends(get_db)):
    row = Allergy(patient_id=patient.id, **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.delete("/{patient_id}/allergies/{allergy_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_allergy(allergy_id: int, patient: Patient = Depends(get_owned_patient), db: Session = Depends(get_db)):
    db.delete(get_child_or_404(db, Allergy, allergy_id, patient))
    db.commit()


# ---------------------------------------------------------------- conditions
@router.get("/{patient_id}/conditions", response_model=list[ConditionOut])
def list_conditions(patient: Patient = Depends(get_owned_patient), db: Session = Depends(get_db)):
    return db.scalars(select(Condition).where(Condition.patient_id == patient.id).order_by(Condition.id)).all()


@router.post("/{patient_id}/conditions", response_model=ConditionOut, status_code=status.HTTP_201_CREATED)
def add_condition(payload: ConditionIn, patient: Patient = Depends(get_owned_patient),
                  db: Session = Depends(get_db)):
    row = Condition(patient_id=patient.id, **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.patch("/{patient_id}/conditions/{condition_id}", response_model=ConditionOut)
def update_condition(condition_id: int, payload: ConditionUpdate, patient: Patient = Depends(get_owned_patient),
                     db: Session = Depends(get_db)):
    row = get_child_or_404(db, Condition, condition_id, patient)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
    db.commit()
    db.refresh(row)
    return row


@router.delete("/{patient_id}/conditions/{condition_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_condition(condition_id: int, patient: Patient = Depends(get_owned_patient),
                     db: Session = Depends(get_db)):
    db.delete(get_child_or_404(db, Condition, condition_id, patient))
    db.commit()


# --------------------------------------------------------------- medications
@router.get("/{patient_id}/medications", response_model=list[MedicationOut])
def list_medications(status_filter: str | None = None, patient: Patient = Depends(get_owned_patient),
                     db: Session = Depends(get_db)):
    q = select(Medication).where(Medication.patient_id == patient.id)
    if status_filter in ("active", "stopped"):
        q = q.where(Medication.status == status_filter)
    return db.scalars(q.order_by(Medication.id)).all()


@router.post("/{patient_id}/medications", status_code=status.HTTP_201_CREATED)
def add_medication(payload: MedicationIn, confirm_uncertain: bool = False,
                   patient: Patient = Depends(get_owned_patient), db: Session = Depends(get_db)):
    """Add a medication. The name is matched to the dataset first.

    Unknown / ambiguous / misspelled names are rejected (422) with suggestions unless
    `confirm_uncertain=true` is sent, which records the name as entered (unverified).
    """
    query = " ".join(p for p in (payload.name, payload.strength) if p)
    res = get_core().resolve_product(query, dosage_form=payload.dosage_form)
    certain = res["matched"] and res["status"] in ("exact", "generic")
    if not certain and not confirm_uncertain:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, {
            "message": "Medicine could not be confirmed. Choose a suggestion or confirm the name.",
            "status": res["status"], "reasons": res["reasons"], "candidates": res["candidates"],
        })
    product = res.get("product") or {}
    med = Medication(
        patient_id=patient.id, name=payload.name, dose=payload.dose, frequency=payload.frequency,
        duration=payload.duration, start_date=payload.start_date or date.today(), end_date=payload.end_date,
        # An uncertain name the user chose to keep "as typed" is stored unverified: we do not
        # silently replace it with the fuzzy guess (the user did not pick that suggestion).
        brand=res.get("brand") if certain else None,
        generic=res.get("generic_display") or res.get("generic") if certain else None,
        strength=(product.get("strength") if certain else None) or payload.strength,
        dosage_form=(product.get("dosage_form") if certain else None) or payload.dosage_form,
        match_status=res["status"] if certain else "unverified",
        source="manual",
    )
    db.add(med)
    db.commit()
    db.refresh(med)
    return {"medication": MedicationOut.model_validate(med),
            "resolution": {k: res[k] for k in ("status", "confidence", "needs_review", "reasons")}}


@router.patch("/{patient_id}/medications/{medication_id}", response_model=MedicationOut)
def update_medication(medication_id: int, payload: MedicationUpdate, patient: Patient = Depends(get_owned_patient),
                      db: Session = Depends(get_db)):
    med = get_child_or_404(db, Medication, medication_id, patient)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(med, key, value)
    if payload.status == "stopped" and not med.end_date:
        med.end_date = date.today()
    db.commit()
    db.refresh(med)
    return med


@router.delete("/{patient_id}/medications/{medication_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_medication(medication_id: int, patient: Patient = Depends(get_owned_patient),
                      db: Session = Depends(get_db)):
    db.delete(get_child_or_404(db, Medication, medication_id, patient))
    db.commit()


# ------------------------------------------------------------ medical reports
@router.get("/{patient_id}/reports", response_model=list[MedicalReportOut])
def list_reports(patient: Patient = Depends(get_owned_patient), db: Session = Depends(get_db)):
    return db.scalars(select(MedicalReport).where(MedicalReport.patient_id == patient.id)
                      .order_by(MedicalReport.id.desc())).all()


@router.post("/{patient_id}/reports", response_model=MedicalReportOut, status_code=status.HTTP_201_CREATED)
async def upload_report(title: str = Form(..., min_length=2, max_length=200),
                        report_date: date | None = Form(None), notes: str | None = Form(None, max_length=2000),
                        file: UploadFile = File(...), patient: Patient = Depends(get_owned_patient),
                        user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    data, mime = await storage.read_validated_upload(file)
    stored = storage.save_bytes(user.id, data, mime)
    row = MedicalReport(patient_id=patient.id, title=title.strip(), report_date=report_date, notes=notes,
                        original_filename=storage.safe_display_name(file.filename), stored_filename=stored,
                        mime_type=mime, file_size=len(data))
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/{patient_id}/reports/{report_id}/file")
def download_report(report_id: int, patient: Patient = Depends(get_owned_patient), db: Session = Depends(get_db)):
    row = get_child_or_404(db, MedicalReport, report_id, patient)
    return FileResponse(storage.resolve_stored(row.stored_filename), media_type=row.mime_type,
                        filename=row.original_filename)


@router.delete("/{patient_id}/reports/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report(report_id: int, patient: Patient = Depends(get_owned_patient), db: Session = Depends(get_db)):
    row = get_child_or_404(db, MedicalReport, report_id, patient)
    storage.delete_stored(row.stored_filename)
    db.delete(row)
    db.commit()
