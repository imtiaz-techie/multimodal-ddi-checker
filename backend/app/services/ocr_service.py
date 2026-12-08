"""Prescription pipeline: Upload -> OCR -> Extraction -> Confidence -> Review -> Confirm.

This service performs the first four steps and stores the result as
PrescriptionItem rows with `needs_review` flags. Safety analysis only uses items
after the user has confirmed them (see prescriptions routes + safety_service).
"""

from __future__ import annotations

import logging
from typing import Any

from backend.app.core.config import get_settings
from backend.app.models import Prescription, PrescriptionItem
from backend.app.services import gemini_client
from backend.app.services.engine import get_core
from rxlens_ocr import analyze_prescription_text, extract_from_bytes, ocr_available

log = logging.getLogger("rxlens.ocr")


class OCRFailed(RuntimeError):
    pass


def extract_text(data: bytes, mime: str) -> dict[str, Any]:
    """Choose the OCR engine (Gemini if configured and allowed, else Tesseract)."""
    engine = get_settings().ocr_engine.lower()
    errors = []
    if engine in ("auto", "gemini") and gemini_client.is_available():
        try:
            text = gemini_client.transcribe_prescription(data, mime)
            lines = [{"text": line.strip(), "confidence": None} for line in text.splitlines() if line.strip()]
            return {"engine": "gemini-vision", "lines": lines, "text": text}
        except Exception as exc:  # network / quota / safety errors -> fall back
            log.warning("Gemini OCR failed, falling back to Tesseract: %s", type(exc).__name__)
            errors.append(f"Gemini unavailable ({type(exc).__name__})")
    if engine == "gemini" and not gemini_client.is_available():
        errors.append("OCR_ENGINE=gemini but GEMINI_API_KEY is not set")
    if mime != "application/pdf" and not ocr_available():
        raise OCRFailed("; ".join(errors + ["Tesseract OCR is not installed (set TESSERACT_CMD)"]))
    try:
        result = extract_from_bytes(data, mime)
    except RuntimeError as exc:
        raise OCRFailed("; ".join(errors + [str(exc)])) from exc
    except ValueError as exc:
        raise OCRFailed(str(exc)) from exc
    if errors:
        result["engine"] += " (fallback)"
    return result


def build_items(text: str, line_confidences: list[float | None] | None = None) -> list[PrescriptionItem]:
    """Parse text into review items (medicine, candidate and uncertain lines)."""
    core = get_core()
    analysis = analyze_prescription_text(text, resolver=core.resolve_product,
                                         line_confidences=line_confidences)
    rows = sorted(analysis["items"] + analysis["uncertain_lines"], key=lambda r: r.get("line_index", 0))
    items = []
    for pos, row in enumerate(rows):
        res = row.get("resolution") or {}
        items.append(PrescriptionItem(
            position=pos,
            raw_line=row["raw_line"],
            kind=row["kind"],
            medicine_query=row["medicine_query"] or "",
            strength=row.get("strength"),
            dosage_form=row.get("dosage_form"),
            dose=row.get("dose"),
            frequency=row.get("frequency"),
            duration=row.get("duration"),
            instructions=row.get("instructions"),
            confidence=row.get("confidence") or 0.0,
            ocr_confidence=row.get("ocr_confidence"),
            needs_review=bool(row.get("needs_review", True)),
            match_status=res.get("status"),
            resolved_brand=res.get("brand"),
            resolved_generic=res.get("generic"),
            reasons=row.get("reasons") or [],
            candidates=(res.get("candidates") or [])[:5],
            confirmed=False,
            excluded=row["kind"] == "uncertain",
        ))
    return items


def refresh_item_resolution(item: PrescriptionItem) -> None:
    """Re-run matching after the user edited an item."""
    query = " ".join(p for p in (item.medicine_query, item.strength) if p)
    res = get_core().resolve_product(query, dosage_form=item.dosage_form or None)
    item.match_status = res["status"]
    item.resolved_brand = res.get("brand")
    item.resolved_generic = res.get("generic")
    item.reasons = list(res.get("reasons") or [])
    item.candidates = (res.get("candidates") or [])[:5]
    item.needs_review = bool(res["needs_review"] or not res["matched"])
    if item.kind == "uncertain" and res["matched"]:
        item.kind = "candidate"


def process_prescription(prescription: Prescription, data: bytes | None, mime: str | None,
                         text: str | None = None) -> Prescription:
    """Run OCR (or take typed text) and attach review items to the prescription."""
    line_confs = None
    if text is None:
        try:
            result = extract_text(data or b"", mime or "")
        except OCRFailed as exc:
            prescription.status = "failed"
            prescription.error = str(exc)
            return prescription
        prescription.ocr_engine = result["engine"]
        text = result["text"]
        line_confs = [l.get("confidence") for l in result["lines"]]
    else:
        prescription.ocr_engine = "manual-text"
    prescription.raw_text = text
    prescription.items = build_items(text, line_confs if (prescription.ocr_engine or "").startswith("tesseract") else None)
    prescription.status = "needs_review"
    if not prescription.items:
        prescription.error = "No medicine lines were found. You can add medicines manually in the review step."
    return prescription
