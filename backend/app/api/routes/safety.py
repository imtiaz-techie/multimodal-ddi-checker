"""Safety checks (DDI, duplicates, allergy, condition, RAG evidence) and PDF reports."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_child_or_404, get_current_user, get_owned_patient
from backend.app.database.session import get_db
from backend.app.models import Patient, SafetyCheck
from backend.app.schemas import RagQueryIn, SafetyCheckIn, SafetyCheckSummary
from backend.app.services.rag_service import get_rag
from backend.app.services.report_service import build_pdf
from backend.app.services.safety_service import run_safety_check

router = APIRouter(tags=["safety & reports"])


@router.post("/api/patients/{patient_id}/safety-checks", status_code=status.HTTP_201_CREATED)
def create_safety_check(payload: SafetyCheckIn, patient: Patient = Depends(get_owned_patient),
                        db: Session = Depends(get_db)):
    check = run_safety_check(db, patient, payload.include_active_medications, payload.prescription_id,
                             payload.extra_medicines, payload.explain)
    return {"id": check.id, "created_at": check.created_at, **check.result}


@router.get("/api/patients/{patient_id}/safety-checks", response_model=list[SafetyCheckSummary])
def list_safety_checks(patient: Patient = Depends(get_owned_patient), db: Session = Depends(get_db)):
    return db.scalars(select(SafetyCheck).where(SafetyCheck.patient_id == patient.id)
                      .order_by(SafetyCheck.id.desc())).all()


@router.get("/api/patients/{patient_id}/safety-checks/{check_id}")
def get_safety_check(check_id: int, patient: Patient = Depends(get_owned_patient), db: Session = Depends(get_db)):
    check = get_child_or_404(db, SafetyCheck, check_id, patient)
    return {"id": check.id, "created_at": check.created_at, **check.result}


@router.get("/api/patients/{patient_id}/safety-checks/{check_id}/report.pdf")
def download_report(check_id: int, patient: Patient = Depends(get_owned_patient), db: Session = Depends(get_db)):
    check = get_child_or_404(db, SafetyCheck, check_id, patient)
    pdf = build_pdf(check)
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="rxlens-report-{check.id}.pdf"',
                             "Cache-Control": "no-store"})


@router.post("/api/rag/query", dependencies=[Depends(get_current_user)])
def rag_query(payload: RagQueryIn):
    """Ask a question answered only from retrieved monograph text (with citations)."""
    return get_rag().answer_question(payload.question, payload.ingredients)
