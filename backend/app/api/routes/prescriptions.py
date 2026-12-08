"""Prescription workflow:
   Upload (JPEG/PNG/PDF) or paste text -> OCR -> extraction -> confidence ->
   USER REVIEW (edit / confirm / exclude each line) -> CONFIRM -> medications saved.
Safety analysis refuses unconfirmed prescriptions (see safety_service)."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_child_or_404, get_current_user, get_owned_patient
from backend.app.database.session import get_db
from backend.app.models import Medication, Patient, Prescription, PrescriptionItem, User
from backend.app.schemas import PrescriptionOut, PrescriptionReviewIn, PrescriptionTextIn
from backend.app.services import ocr_service, storage
from rxlens_text import normalize_brand, split_ingredients

router = APIRouter(prefix="/api/patients/{patient_id}/prescriptions", tags=["prescriptions"])


@router.get("", response_model=list[PrescriptionOut])
def list_prescriptions(patient: Patient = Depends(get_owned_patient), db: Session = Depends(get_db)):
    return db.scalars(select(Prescription).where(Prescription.patient_id == patient.id)
                      .order_by(Prescription.id.desc())).all()


@router.post("/upload", response_model=PrescriptionOut, status_code=status.HTTP_201_CREATED)
async def upload_prescription(file: UploadFile = File(...), prescriber: str | None = Form(None, max_length=200),
                              issued_on: date | None = Form(None), patient: Patient = Depends(get_owned_patient),
                              user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    data, mime = await storage.read_validated_upload(file)
    stored = storage.save_bytes(user.id, data, mime)
    rx = Prescription(patient_id=patient.id, input_type="pdf" if mime == "application/pdf" else "image",
                      original_filename=storage.safe_display_name(file.filename), stored_filename=stored,
                      mime_type=mime, file_size=len(data), prescriber=prescriber, issued_on=issued_on)
    # OCR / Gemini are slow blocking calls: run them in a worker thread so the server
    # keeps answering other requests (an async route must never block the event loop).
    await run_in_threadpool(ocr_service.process_prescription, rx, data, mime)
    db.add(rx)
    db.commit()
    db.refresh(rx)
    return rx


@router.post("/text", response_model=PrescriptionOut, status_code=status.HTTP_201_CREATED)
def prescription_from_text(payload: PrescriptionTextIn, patient: Patient = Depends(get_owned_patient),
                           db: Session = Depends(get_db)):
    rx = Prescription(patient_id=patient.id, input_type="text", prescriber=payload.prescriber,
                      issued_on=payload.issued_on)
    ocr_service.process_prescription(rx, None, None, text=payload.text)
    db.add(rx)
    db.commit()
    db.refresh(rx)
    return rx


@router.get("/{prescription_id}", response_model=PrescriptionOut)
def get_prescription(prescription_id: int, patient: Patient = Depends(get_owned_patient),
                     db: Session = Depends(get_db)):
    return get_child_or_404(db, Prescription, prescription_id, patient)


@router.get("/{prescription_id}/file")
def get_prescription_file(prescription_id: int, patient: Patient = Depends(get_owned_patient),
                          db: Session = Depends(get_db)):
    rx = get_child_or_404(db, Prescription, prescription_id, patient)
    if not rx.stored_filename:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This prescription was entered as text.")
    return FileResponse(storage.resolve_stored(rx.stored_filename), media_type=rx.mime_type,
                        filename=rx.original_filename or "prescription")


@router.put("/{prescription_id}/review", response_model=PrescriptionOut)
def review_prescription(prescription_id: int, payload: PrescriptionReviewIn,
                        patient: Patient = Depends(get_owned_patient), db: Session = Depends(get_db)):
    """Edit, add, confirm or exclude extracted items. Edited names are re-matched."""
    rx = get_child_or_404(db, Prescription, prescription_id, patient)
    if rx.status == "confirmed":
        raise HTTPException(status.HTTP_409_CONFLICT, "This prescription is already confirmed.")
    by_id = {i.id: i for i in rx.items}
    for upd in payload.items:
        data = upd.model_dump(exclude_unset=True)
        item_id = data.pop("id", None)
        if item_id is None:
            if not (upd.medicine_query or "").strip():
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "New items need a medicine name.")
            item = PrescriptionItem(position=len(rx.items), raw_line="(added during review)", kind="candidate",
                                    medicine_query="", confidence=1.0)
            rx.items.append(item)
        else:
            item = by_id.get(item_id)
            if item is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, f"Item {item_id} not found.")
        text_changed = any(k in data for k in ("medicine_query", "strength", "dosage_form"))
        for key, value in data.items():
            setattr(item, key, value.strip() if isinstance(value, str) else value)
        if text_changed or item_id is None:
            ocr_service.refresh_item_resolution(item)
            if "confirmed" not in data:
                item.confirmed = False
        if item.excluded:
            item.confirmed = False
    db.commit()
    db.refresh(rx)
    return rx


def _ingredient_key(generic: str | None, name: str | None) -> str:
    """Comparable key: base ingredients of the generic, or the normalized name if unverified."""
    if generic:
        return " + ".join(sorted(split_ingredients(generic)))
    return "name:" + normalize_brand(name or "")


@router.post("/{prescription_id}/confirm", response_model=PrescriptionOut)
def confirm_prescription(prescription_id: int, on_existing: Literal["ask", "skip", "add"] = "ask",
                         patient: Patient = Depends(get_owned_patient), db: Session = Depends(get_db)):
    """Every item must be either confirmed or excluded. Confirmed items become medications.

    If a confirmed item is already in the patient's ACTIVE medication list (same active
    ingredients), the API answers 409 with the list of overlaps unless `on_existing` says
    what to do: `skip` (do not add those again) or `add` (add anyway).
    """
    rx = get_child_or_404(db, Prescription, prescription_id, patient)
    if rx.status == "confirmed":
        raise HTTPException(status.HTTP_409_CONFLICT, "This prescription is already confirmed.")
    pending = [i for i in rx.items if not i.confirmed and not i.excluded]
    if pending:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, {
            "message": "Each line must be confirmed or excluded before the prescription can be confirmed.",
            "pending_items": [i.id for i in pending]})
    confirmed = [i for i in rx.items if i.confirmed and not i.excluded]
    if not confirmed:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "No confirmed medicine in this prescription.")
    for item in confirmed:
        if not item.medicine_query.strip():
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Item {item.id} has no medicine name.")

    active = db.scalars(select(Medication).where(Medication.patient_id == patient.id,
                                                 Medication.status == "active")).all()
    active_by_key: dict[str, Medication] = {}
    for med in active:
        active_by_key.setdefault(_ingredient_key(med.generic, med.brand or med.name), med)
    overlaps = []
    for item in confirmed:
        existing = active_by_key.get(_ingredient_key(item.resolved_generic, item.resolved_brand or item.medicine_query))
        if existing is not None:
            overlaps.append((item, existing))
    if overlaps and on_existing == "ask":
        raise HTTPException(status.HTTP_409_CONFLICT, {
            "message": "Some medicines are already in the active medication list.",
            "already_active": [{
                "item_id": item.id, "medicine": item.medicine_query, "strength": item.strength,
                "existing_id": med.id, "existing": " ".join(p for p in (med.brand or med.name, med.strength) if p),
                "existing_source": med.source, "existing_prescription_id": med.prescription_id,
            } for item, med in overlaps]})
    skip_ids = {item.id for item, _ in overlaps} if on_existing == "skip" else set()

    for item in confirmed:
        if item.id in skip_ids:
            continue
        db.add(Medication(
            patient_id=patient.id, name=item.medicine_query, brand=item.resolved_brand,
            generic=item.resolved_generic, strength=item.strength, dosage_form=item.dosage_form,
            dose=item.dose, frequency=item.frequency, duration=item.duration,
            match_status=item.match_status or "unverified", source="prescription", prescription_id=rx.id,
            start_date=rx.issued_on or date.today(),
        ))
    rx.status = "confirmed"
    rx.confirmed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(rx)
    return rx


@router.delete("/{prescription_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_prescription(prescription_id: int, patient: Patient = Depends(get_owned_patient),
                        db: Session = Depends(get_db)):
    rx = get_child_or_404(db, Prescription, prescription_id, patient)
    storage.delete_stored(rx.stored_filename)
    db.delete(rx)
    db.commit()
