"""PDF clinical summary (ReportLab) for a saved safety check."""

from __future__ import annotations

import io
from datetime import datetime, timezone
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from backend.app.models import SafetyCheck
from rxlens_knowledge import MEDICAL_DISCLAIMER

styles = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=styles["Heading1"], fontSize=16, spaceAfter=4)
H2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=12, spaceBefore=10, spaceAfter=4)
BODY = ParagraphStyle("body", parent=styles["BodyText"], fontSize=9, leading=12)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=8, leading=10, textColor=colors.HexColor("#444444"))
CELL = ParagraphStyle("cell", parent=BODY, fontSize=8, leading=10)


def _p(text, style=BODY) -> Paragraph:
    # Helvetica cannot draw the taka sign; write BDT instead.
    return Paragraph(escape(str(text if text is not None else "-")).replace("৳", "BDT "), style)


def _table(header: list[str], rows: list[list], widths: list[float]) -> Table:
    data = [[_p(h, CELL) for h in header]] + [[_p(c, CELL) for c in r] for r in rows]
    t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef3")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b0b8c0")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return t


def build_pdf(check: SafetyCheck) -> bytes:
    r = check.result
    patient = r.get("patient", {})
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=15 * mm, bottomMargin=15 * mm,
                            title="RxLens AI Clinical Summary", author="RxLens AI")
    s: list = []
    s.append(_p("RxLens AI - Clinical Safety Summary", H1))
    created = check.created_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC") if check.created_at else "-"
    s.append(_p(f"Report generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC} for safety check #{check.id} "
                f"(run {created}).", SMALL))
    s.append(_p("Decision-support only. Not a prescription or a confirmation of safety.", SMALL))

    s.append(_p("Patient", H2))
    s.append(_table(["Name", "Date of birth", "Sex", "Allergies", "Active conditions"], [[
        patient.get("full_name"), patient.get("date_of_birth") or "-", patient.get("sex") or "-",
        ", ".join(patient.get("allergies") or []) or "none recorded",
        ", ".join(patient.get("conditions") or []) or "none recorded",
    ]], [35, 25, 18, 50, 52]))

    s.append(_p("Overall status", H2))
    s.append(_p(r.get("overall_label") or r.get("overall_status")))

    s.append(_p("Medication summary", H2))
    rows = []
    for m in r.get("consolidated_medications", []):
        rows.append([m.get("input"), m.get("brand") if m.get("matched") else "-",
                     m.get("generic") or "-", m.get("strength") or "-", m.get("dosage_form") or "-",
                     "identified" if m.get("matched") else "NOT identified",
                     "yes" if m.get("needs_review") else "no"])
    for u in r.get("unconfirmed_medicines", []):
        rows.append([u["input"], "-", "-", "-", "-", "not analysed (unconfirmed)", "yes"])
    s.append(_table(["Entered", "Brand", "Generic", "Strength", "Form", "Status", "Review"], rows,
                    [30, 25, 32, 20, 28, 30, 15]))

    s.append(_p("Drug-drug interactions (structured rules)", H2))
    alerts = r.get("ddi_alerts", [])
    if alerts:
        s.append(_table(["Medicines", "Severity", "Effect", "Recommendation", "Source"],
                        [[" + ".join(a["medicines"]), a["severity"], a["effect"], a["recommendation"],
                          a["source"]] for a in alerts], [32, 18, 45, 45, 40]))
    else:
        s.append(_p("No structured-rule interaction matched. This does not confirm safety."))

    mentions = r.get("monograph_mentions", [])
    s.append(_p("Monograph text mentions (not graded)", H2))
    if mentions:
        s.append(_table(["Medicines", "Monograph", "Excerpt", "Reference"],
                        [[" + ".join(m["medicines"]), m["monograph"], m["excerpt"][:300],
                          m.get("monograph_link") or "-"] for m in mentions], [30, 30, 70, 50]))
    else:
        s.append(_p("None found in the bundled monograph text."))

    dups = r.get("duplicate_therapy_alerts", [])
    s.append(_p("Duplicate therapy", H2))
    s.append(_table(["Severity", "Finding"], [[d["severity"], d["message"]] for d in dups], [25, 155])
             if dups else _p("No duplicate active ingredient or same-class duplication found."))

    allergy = r.get("allergy_alerts", [])
    s.append(_p("Allergy warnings", H2))
    s.append(_table(["Medicine", "Allergy", "Severity", "Certainty", "Explanation"],
                    [[a["medicine"], a["allergy"], a["severity"], a["certainty"], a["message"]] for a in allergy],
                    [30, 25, 18, 20, 87]) if allergy else _p("No allergy warning."))

    cond = r.get("condition_warnings", [])
    s.append(_p("Condition warnings", H2))
    s.append(_table(["Condition", "Medicine", "Severity", "Finding", "Evidence"],
                    [[c["condition"], c["medicine"], c["severity"], c["message"],
                      c.get("excerpt") or c.get("source")] for c in cond], [22, 28, 18, 55, 57])
             if cond else _p("No condition warning."))

    evidence = r.get("evidence", [])
    if evidence:
        s.append(_p("Retrieved clinical evidence (RAG)", H2))
        for e in evidence:
            label = "AI-generated summary grounded in the excerpts" if e.get("ai_generated") else "Retrieved text"
            s.append(_p(f"{' + '.join(e['ingredients'])} - {e['status']} ({label})", BODY))
            s.append(_p(e.get("answer") or "", SMALL))
            for c in e.get("citations", [])[:4]:
                s.append(_p(f"[{c['n']}] {c['generic_name']} - {c['section']}: {c.get('monograph_link') or ''}", SMALL))
            s.append(Spacer(1, 3))

    alts = r.get("alternatives", {})
    if alts:
        s.append(_p("Price comparison of eligible alternatives", H2))
        s.append(_p("Same active ingredient, strength and dosage form only. Prices from the bundled dataset "
                    "and may be outdated.", SMALL))
        rows = []
        for query, rep in alts.items():
            t = rep["target"]
            rows.append([query, f"{t['brand_name']} (current)", t["manufacturer"],
                         _price(t), "-"])
            for a in rep["alternatives"]:
                rows.append(["", a["brand_name"], a["manufacturer"], _price(a),
                             f"{a['savings_vs_target_pct']}%" if a.get("savings_vs_target_pct") is not None else "-"])
        s.append(_table(["For", "Brand", "Manufacturer", "Unit price", "Saving"], rows, [32, 35, 50, 40, 23]))

    gaps = r.get("information_gaps", [])
    if gaps or r.get("rule_notes"):
        s.append(_p("Limitations and missing information", H2))
        for g in gaps + r.get("rule_notes", []):
            s.append(_p(f"- {g}", SMALL))

    s.append(_p("Sources", H2))
    s.append(_p("medicine.csv and generic.csv (Bangladeshi medicine catalog and monographs bundled with RxLens); "
                "RxLens curated rule set (rxlens_knowledge.py). Monograph links point to the original "
                "prescribing information.", SMALL))
    s.append(_p("Medical disclaimer", H2))
    s.append(_p(MEDICAL_DISCLAIMER))
    doc.build(s)
    return buf.getvalue()


def _price(item: dict) -> str:
    if item.get("unit_price") is None:
        return "unavailable"
    return f"BDT {item['unit_price']:.2f} {item.get('unit_basis') or ''}"
