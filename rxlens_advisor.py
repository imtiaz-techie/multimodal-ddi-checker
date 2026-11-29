import re
from typing import Any, Dict, List, Optional


class RxLensAdvisor:
    """Adds price-ranked generic alternatives, safety synthesis, and report export on top of core & PHR UI."""

    def __init__(self, phr_ui):
        self.ui = phr_ui
        self.core = phr_ui.engine
        self.ddi = phr_ui.ddi_engine
        self.phr = phr_ui.phr

    def rank_alternatives_by_price(
        self,
        query: str,
        same_dosage_form_only: bool = False,
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """Return equivalent medicines ranked from lowest to highest extracted price."""
        resolved = self.ddi.resolve_medicine(query)
        target_form = None
        if isinstance(resolved, dict) and isinstance(resolved.get("raw"), dict):
            target_form = str(resolved["raw"].get("dosage form") or "").strip().lower() or None

        raw_alts = self.core.find_equivalent_alternatives(query, limit=max(limit * 4, 20))
        if not isinstance(raw_alts, list):
            return []

        filtered: List[Dict[str, Any]] = []
        for item in raw_alts:
            if not isinstance(item, dict):
                continue
            item_form = str(item.get("dosage_form") or "").strip().lower()
            if same_dosage_form_only and target_form and item_form and item_form != target_form:
                continue

            price_val = item.get("extracted_price")
            if price_val is None:
                pkg = str(item.get("package_size") or "")
                m = re.search(r"(\d+(?:\.\d+)?)", pkg.replace(",", ""))
                price_val = float(m.group(1)) if m else None
            else:
                try:
                    price_val = float(price_val)
                except (TypeError, ValueError):
                    price_val = None

            enriched = dict(item)
            enriched["numeric_price"] = price_val
            enriched["has_price"] = price_val is not None
            filtered.append(enriched)

        # Sort priced options ascending first, then unpriced options
        ranked = sorted(
            filtered,
            key=lambda x: (0 if x["has_price"] else 1, x["numeric_price"] if x["has_price"] is not None else float("inf")),
        )

        for idx, row in enumerate(ranked[:limit], start=1):
            row["price_rank"] = idx
        return ranked[:limit]

    def evaluate_patient_safety(self, prescription_text: str) -> Dict[str, Any]:
        """Combine DDI check with generic contraindication/allergy/condition insights."""
        base_result = self.ui.run_ddi_check(prescription_text)
        if not isinstance(base_result, dict):
            base_result = {"raw_result": base_result}

        allergies = [str(a).strip().lower() for a in getattr(self.phr, "allergies", []) or []]
        conditions = [str(c).strip().lower() for c in getattr(self.phr, "conditions", []) or []]

        meds = base_result.get("consolidated_medications") or []
        extra_allergy_alerts: List[Dict[str, Any]] = []
        extra_condition_warnings: List[Dict[str, Any]] = []
        safety_profiles: List[Dict[str, Any]] = []

        for med in meds:
            if not isinstance(med, dict):
                continue
            generic = str(med.get("generic") or med.get("input") or "").strip()
            brand = str(med.get("brand") or med.get("input") or "").strip()
            g_low = generic.lower()
            b_low = brand.lower()

            info = self.core.get_generic_safety_info(generic) if generic else None
            drug_class = str((info or {}).get("drug_class") or "").lower()
            contra_html = str((info or {}).get("contraindications_description") or "")
            contra_text = re.sub(r"<[^>]+>", " ", contra_html)
            contra_text = re.sub(r"\s+", " ", contra_text).strip().lower()

            if generic or brand:
                safety_profiles.append({
                    "brand": brand,
                    "generic": generic,
                    "drug_class": (info or {}).get("drug_class"),
                    "contraindication_summary": contra_text[:240] if contra_text else None,
                })

            for allergy in allergies:
                if not allergy:
                    continue
                if allergy in g_low or allergy in b_low or allergy in drug_class or allergy in contra_text:
                    extra_allergy_alerts.append({
                        "allergy": allergy,
                        "medicine": brand or generic,
                        "generic": generic,
                        "source": "phr_and_generic_safety",
                    })

            for cond in conditions:
                if not cond:
                    continue
                matched_keyword = cond
                if cond == "kidney" and any(k in contra_text for k in ["renal", "kidney", "nephro"]):
                    matched_keyword = "renal/kidney"
                elif cond == "liver" and any(k in contra_text for k in ["hepatic", "liver", "hepato"]):
                    matched_keyword = "hepatic/liver"

                if cond in contra_text or matched_keyword != cond:
                    extra_condition_warnings.append({
                        "condition": cond,
                        "matched_in": matched_keyword,
                        "medicine": brand or generic,
                        "generic": generic,
                    })

        merged = dict(base_result)
        existing_allergy = list(base_result.get("allergy_alerts") or [])
        existing_cond = list(base_result.get("condition_warnings") or [])

        merged["allergy_alerts"] = existing_allergy + [
            a for a in extra_allergy_alerts if a not in existing_allergy
        ]
        merged["condition_warnings"] = existing_cond + [
            c for c in extra_condition_warnings if c not in existing_cond
        ]
        merged["safety_profiles"] = safety_profiles
        return merged

    def build_report_text(self, prescription_text: str, alt_query: Optional[str] = None) -> str:
        """Build a clean text summary suitable for display or export."""
        safety = self.evaluate_patient_safety(prescription_text)
        lines: List[str] = ["=== RxLens AI Clinical & Price Report ==="]

        patient_name = getattr(self.phr, "patient_name", None) or getattr(self.phr, "name", "Patient")
        lines.append(f"Patient: {patient_name}")
        lines.append(f"DDI Alerts: {len(safety.get('ddi_alerts') or [])}")
        for alert in safety.get("ddi_alerts") or []:
            lines.append(f"  - {alert}")

        lines.append(f"Allergy Alerts: {len(safety.get('allergy_alerts') or [])}")
        for a in safety.get("allergy_alerts") or []:
            lines.append(f"  - {a}")

        lines.append(f"Condition Warnings: {len(safety.get('condition_warnings') or [])}")
        for c in safety.get("condition_warnings") or []:
            lines.append(f"  - {c}")

        target_alt = alt_query
        if not target_alt:
            meds = safety.get("consolidated_medications") or []
            if meds and isinstance(meds[0], dict):
                target_alt = meds[0].get("brand") or meds[0].get("input")

        if target_alt:
            ranked = self.rank_alternatives_by_price(str(target_alt), limit=3)
            lines.append(f"Price-Ranked Alternatives for '{target_alt}':")
            for r in ranked:
                lines.append(
                    f"  #{r.get('price_rank')} {r.get('brand_name')} ({r.get('strength')}, {r.get('dosage_form')}) - Price: {r.get('numeric_price')}"
                )

        return "\n".join(lines)
