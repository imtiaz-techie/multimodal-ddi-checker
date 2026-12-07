"""Builds a full safety analysis for one patient and stores it.

Inputs come only from confirmed sources:
  * the patient's ACTIVE medications (already confirmed when they were saved),
  * a prescription whose items the user has reviewed and CONFIRMED,
  * extra medicine names typed for this check (fuzzy / ambiguous names are NOT
    analysed; they are returned as "unconfirmed" so the user can choose).
"""

from __future__ import annotations

import json
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import Allergy, Condition, Medication, Patient, Prescription, SafetyCheck
from backend.app.services.engine import get_core, get_ddi
from backend.app.services.rag_service import get_rag
from rxlens_ddi import _class_of, _search_terms
from rxlens_knowledge import ALLERGY_CLASSES

MAX_EXPLANATIONS = 6


def _query_for(name: str, strength: str | None, dosage_form: str | None) -> str:
    parts = []
    if dosage_form:
        parts.append(dosage_form)
    parts.append(name)
    if strength and strength.lower() not in name.lower():
        parts.append(strength)
    return " ".join(p for p in parts if p)


def collect_inputs(db: Session, patient: Patient, include_active: bool, prescription_id: int | None,
                   extra: list[str]) -> tuple[list[str], list[str], list[dict]]:
    queries, sources, unconfirmed = [], [], []
    if include_active:
        meds = db.scalars(select(Medication).where(Medication.patient_id == patient.id,
                                                   Medication.status == "active")).all()
        for m in meds:
            # Confirming a prescription copies its items into the medication list.
            # If that same prescription is also selected, count each item only once.
            if prescription_id is not None and m.prescription_id == prescription_id:
                continue
            queries.append(_query_for(m.brand or m.name, m.strength, None))
            sources.append("active_medication")
    if prescription_id is not None:
        rx = db.get(Prescription, prescription_id)
        if rx is None or rx.patient_id != patient.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Prescription not found.")
        if rx.status != "confirmed":
            raise HTTPException(status.HTTP_409_CONFLICT,
                                "Review and confirm the prescription before running a safety check.")
        for item in rx.items:
            if item.confirmed and not item.excluded:
                # a confirmed fuzzy match uses the catalog brand the user accepted
                queries.append(_query_for(item.resolved_brand or item.medicine_query, item.strength, None))
                sources.append(f"prescription:{rx.id}")
    core = get_core()
    for name in extra:
        res = core.resolve_product(name)
        if res["matched"] and res["status"] in ("exact", "generic"):
            queries.append(name)
            sources.append("entered_for_check")
        elif name.strip().lower() in ("alcohol", "ethanol"):
            queries.append(name)
            sources.append("entered_for_check")
        else:
            unconfirmed.append({"input": name, "status": res["status"], "reasons": res["reasons"],
                                "candidates": res["candidates"]})
    return queries, sources, unconfirmed


def _explanations(result: dict[str, Any]) -> list[dict[str, Any]]:
    """RAG evidence for each flagged pair (structured alerts first, then monograph mentions)."""
    rag = get_rag()
    pairs: list[tuple[str, str]] = []
    for alert in result["ddi_alerts"] + result["monograph_mentions"]:
        a, b = alert["ingredients"]
        if (a, b) not in pairs and (b, a) not in pairs:
            pairs.append((a, b))
    out = []
    for a, b in pairs[:MAX_EXPLANATIONS]:
        labels = {ing: "a member of " + ", ".join(ALLERGY_CLASSES[c]["label"] for c in _class_of(ing))
                  for ing in (a, b) if _class_of(ing)}
        exp = rag.explain_pair(a, b, search_terms_b=_search_terms(b), search_terms_a=_search_terms(a),
                               class_labels=labels)
        exp["evidence_type"] = "retrieved_monograph_text" if exp.get("citations") else "none"
        # Only an actual AI-written answer is labelled AI-generated (not a refusal).
        exp["ai_generated"] = exp.get("mode") == "gemini-grounded" and exp.get("status") == "grounded"
        out.append(exp)
    return out


def _alternatives(result: dict[str, Any]) -> dict[str, Any]:
    core = get_core()
    alts = {}
    for med in result["consolidated_medications"]:
        if med.get("matched") and med.get("product_resolved"):
            report = core.get_alternatives(med["input"], limit=3)
            if report["status"] == "ok":
                alts[med["input"]] = report
    return alts


def run_safety_check(db: Session, patient: Patient, include_active: bool, prescription_id: int | None,
                     extra: list[str], explain: bool = True) -> SafetyCheck:
    queries, sources, unconfirmed = collect_inputs(db, patient, include_active, prescription_id, extra)
    if not queries and not unconfirmed:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "No medicines to check. Add active medications, a confirmed prescription, "
                            "or medicine names.")
    allergies = [a.substance for a in db.scalars(select(Allergy).where(Allergy.patient_id == patient.id))]
    conditions = [c.name for c in db.scalars(select(Condition).where(Condition.patient_id == patient.id,
                                                                      Condition.status == "active"))]
    result = get_ddi().check_interactions(queries, allergies=allergies, conditions=conditions, sources=sources)

    result["unconfirmed_medicines"] = unconfirmed
    for u in unconfirmed:
        result["information_gaps"].append(
            f"'{u['input']}' was not analysed because it could not be confirmed ({u['status']}). "
            "Choose the correct medicine and run the check again.")
    if unconfirmed and result["overall_status"] == "NO_INTERACTION_FOUND_IN_AVAILABLE_EVIDENCE":
        result["overall_status"] = "UNKNOWN_MEDICINE"
        result["overall_label"] = "Unknown or unsupported medicine"
        result["has_risk"] = True

    result["patient"] = {"id": patient.id, "full_name": patient.full_name,
                         "date_of_birth": patient.date_of_birth.isoformat() if patient.date_of_birth else None,
                         "sex": patient.sex, "allergies": allergies, "conditions": conditions}
    result["evidence"] = _explanations(result) if explain else []
    result["alternatives"] = _alternatives(result)

    # make sure everything stored is plain JSON
    clean = json.loads(json.dumps(result, default=str))
    for med in clean["consolidated_medications"]:
        med.pop("raw", None)
        med.pop("variants", None)
    check = SafetyCheck(patient_id=patient.id, overall_status=clean["overall_status"],
                        medicines=[m["input"] for m in clean["consolidated_medications"]]
                        + [u["input"] for u in unconfirmed],
                        result=clean)
    db.add(check)
    db.commit()
    db.refresh(check)
    return check
