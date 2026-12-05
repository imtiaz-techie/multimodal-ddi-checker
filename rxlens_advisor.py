"""Price-ranked alternatives, safety synthesis and a plain-text report on top of the PHR UI.

Fix history (see IMPLEMENTATION_LOG.md, BUG-07):
The previous version read `self.phr.allergies`, `self.phr.conditions` and
`self.phr.patient_name`, which never existed (PHR data lives in
`self.phr.data["patient"]`). Its extra allergy/condition checks therefore always
ran on empty lists and the report always printed "Patient: Patient".
Allergy and condition screening now happens once, in RxLensDDIEngine, using the
real patient profile; this class adds monograph safety profiles and the report.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from rxlens_knowledge import MEDICAL_DISCLAIMER


class RxLensAdvisor:
    """Adds price-ranked generic alternatives, safety synthesis, and report export on top of core & PHR UI."""

    def __init__(self, phr_ui):
        self.ui = phr_ui
        self.core = phr_ui.engine
        self.ddi = phr_ui.ddi_engine
        self.phr = phr_ui.phr

    # ------------------------------------------------------------ patient data
    def patient_profile(self) -> Dict[str, Any]:
        data = self.phr.data if isinstance(getattr(self.phr, "data", None), dict) else {}
        patient = data.get("patient") if isinstance(data.get("patient"), dict) else {}
        return {
            "name": (patient.get("name") or "").strip() or None,
            "age": patient.get("age"),
            "allergies": [str(a).strip() for a in patient.get("allergies") or [] if str(a).strip()],
            "conditions": [str(c).strip() for c in patient.get("conditions") or [] if str(c).strip()],
        }

    # ------------------------------------------------------------ alternatives
    def rank_alternatives_by_price(
        self,
        query: str,
        same_dosage_form_only: bool = True,
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """Equivalent medicines ranked from lowest to highest unit price.

        Eligibility (same ingredient, strength AND dosage form) is always enforced by
        the core engine; `same_dosage_form_only` is kept only for backwards compatibility.
        Items without a comparable price are placed last and flagged, never given a guessed price.
        """
        report = self.core.get_alternatives(query, limit=limit)
        ranked: List[Dict[str, Any]] = []
        for idx, item in enumerate(report.get("alternatives") or [], start=1):
            enriched = dict(item)
            enriched["numeric_price"] = item.get("unit_price") if item.get("price_comparable") else None
            enriched["has_price"] = enriched["numeric_price"] is not None
            enriched["price_rank"] = idx
            ranked.append(enriched)
        return ranked

    # ---------------------------------------------------------------- safety
    def evaluate_patient_safety(self, prescription_text: str) -> Dict[str, Any]:
        """DDI / duplicate / allergy / condition check (with real PHR data) + monograph profiles."""
        result = self.ui.run_ddi_check(prescription_text)
        if not isinstance(result, dict):
            result = {"raw_result": result}

        profiles: List[Dict[str, Any]] = []
        for med in result.get("consolidated_medications") or []:
            if not isinstance(med, dict) or not med.get("matched"):
                continue
            for ingredient in med.get("ingredients") or []:
                mono = self.core.get_monograph(ingredient) if hasattr(self.core, "get_monograph") else None
                contra = ((mono or {}).get("sections") or {}).get("contraindications") or ""
                profiles.append({
                    "brand": med.get("brand"),
                    "generic": ingredient,
                    "drug_class": (mono or {}).get("drug_class"),
                    "contraindication_summary": contra[:240] or None,
                    "monograph_link": (mono or {}).get("monograph_link"),
                    "monograph_available": mono is not None,
                })
        result["safety_profiles"] = profiles
        result["patient"] = self.patient_profile()
        return result

    # ---------------------------------------------------------------- report
    def build_report_text(self, prescription_text: str, alt_query: Optional[str] = None) -> str:
        """Readable text summary suitable for display or export."""
        safety = self.evaluate_patient_safety(prescription_text)
        patient = safety["patient"]
        lines: List[str] = ["=== RxLens AI Clinical & Price Report ==="]
        lines.append(f"Patient: {patient['name'] or 'Not recorded'}"
                     + (f", age {patient['age']}" if patient.get("age") else ""))
        lines.append(f"Allergies on record: {', '.join(patient['allergies']) or 'none recorded'}")
        lines.append(f"Conditions on record: {', '.join(patient['conditions']) or 'none recorded'}")
        lines.append(f"Overall status: {safety.get('overall_label', safety.get('overall_status'))}")

        lines.append("Medicines checked:")
        for med in safety.get("consolidated_medications") or []:
            status = "identified" if med.get("matched") else "NOT identified"
            lines.append(f"  - {med.get('input')} -> {med.get('generic') or '?'} ({status})")

        lines.append(f"DDI Alerts: {len(safety.get('ddi_alerts') or [])}")
        for a in safety.get("ddi_alerts") or []:
            lines.append(f"  - [{a['severity']}] {a['pair']}: {a['effect']} {a['recommendation']}")
        mentions = safety.get("monograph_mentions") or []
        lines.append(f"Monograph mentions (not graded): {len(mentions)}")
        for m in mentions:
            lines.append(f"  - {m['why']} \"{m['excerpt'][:160]}\"")
        dups = safety.get("duplicate_therapy_alerts") or []
        lines.append(f"Duplicate Therapy Alerts: {len(dups)}")
        for d in dups:
            lines.append(f"  - {d['message']}")
        lines.append(f"Allergy Alerts: {len(safety.get('allergy_alerts') or [])}")
        for a in safety.get("allergy_alerts") or []:
            lines.append(f"  - [{a['severity']}, {a['certainty']}] {a['message']}")
        lines.append(f"Condition Warnings: {len(safety.get('condition_warnings') or [])}")
        for c in safety.get("condition_warnings") or []:
            lines.append(f"  - [{c['severity']}] {c['message']}")
        for gap in safety.get("information_gaps") or []:
            lines.append(f"Note: {gap}")

        target_alt = alt_query
        if not target_alt:
            meds = safety.get("consolidated_medications") or []
            if meds and isinstance(meds[0], dict):
                target_alt = meds[0].get("input")
        if target_alt:
            ranked = self.rank_alternatives_by_price(str(target_alt), limit=3)
            lines.append(f"Price-Ranked Alternatives for '{target_alt}':")
            if not ranked:
                lines.append("  (no eligible alternative, or the exact product could not be identified)")
            for r in ranked:
                price = (f"{r['unit_price']} BDT {r['unit_basis']}" if r.get("unit_price") is not None
                         else "price unavailable")
                lines.append(
                    f"  #{r.get('price_rank')} {r.get('brand_name')} ({r.get('strength')}, "
                    f"{r.get('dosage_form')}, {r.get('manufacturer')}) - {price}"
                )

        lines.append("")
        lines.append("Disclaimer: " + MEDICAL_DISCLAIMER)
        return "\n".join(lines)
