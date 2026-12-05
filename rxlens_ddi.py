"""RxLens safety engine: consolidation, DDI, duplicate therapy, allergy and condition screening.

Output is split into clearly separated evidence types:
  structured_rule          - curated RxLens rules (rxlens_knowledge.py)
  monograph_text_mention   - the bundled generic.csv monograph text mentions the other drug
  class_membership         - drug-class membership (allergy / duplicate therapy)
  contraindication_text    - patient condition appears in the contraindication text
AI-generated explanations are NOT produced here (see the backend RAG service).

Safety states (a missing warning never means "safe"):
  KNOWN_INTERACTION                          a structured rule matched
  MONOGRAPH_MENTION                          monograph text mentions the combination
  NO_INTERACTION_FOUND_IN_AVAILABLE_EVIDENCE nothing found in the bundled data
  INSUFFICIENT_EVIDENCE                      a monograph has no interaction text
  UNKNOWN_MEDICINE                           a medicine could not be identified
"""

from __future__ import annotations

import re
from itertools import combinations
from typing import Any

from rxlens_knowledge import (
    ALLERGY_CLASSES,
    CONDITION_RULES,
    CONDITION_SYNONYMS,
    DDI_RULES,
    INGREDIENT_CLASS_TERMS,
    LIFESTYLE_EXPOSURES,
    MEDICAL_DISCLAIMER,
    RULE_SOURCE,
    SEVERITY_SCALE,
)
from rxlens_text import (
    contains_word,
    find_sentences,
    normalize_brand,
    normalize_ingredient,
    parse_medicine_query,
    split_ingredients,
)

# Pair / overall states
KNOWN_INTERACTION = "KNOWN_INTERACTION"
MONOGRAPH_MENTION = "MONOGRAPH_MENTION"
NO_INTERACTION_FOUND = "NO_INTERACTION_FOUND_IN_AVAILABLE_EVIDENCE"
INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
UNKNOWN_MEDICINE = "UNKNOWN_MEDICINE"
REQUIRES_VERIFICATION = "REQUIRES_PROFESSIONAL_VERIFICATION"

STATE_LABELS = {
    KNOWN_INTERACTION: "Known interaction detected",
    MONOGRAPH_MENTION: "Possible interaction mentioned in monograph text",
    NO_INTERACTION_FOUND: "No interaction found in the available evidence (not a confirmation of safety)",
    INSUFFICIENT_EVIDENCE: "Insufficient clinical evidence in the bundled data",
    UNKNOWN_MEDICINE: "Unknown or unsupported medicine",
    REQUIRES_VERIFICATION: "Requires professional verification",
}

MONOGRAPH_SOURCE = "generic.csv monograph text (bundled dataset)"


def _class_of(ingredient: str) -> list[str]:
    return [key for key, cls in ALLERGY_CLASSES.items() if ingredient in cls["members"]]


def _search_terms(ingredient: str) -> list[str]:
    """Names a monograph might use for this ingredient: itself + class words."""
    terms = [ingredient]
    terms += INGREDIENT_CLASS_TERMS.get(ingredient, [])
    for key in _class_of(ingredient):
        if key == "nsaid":
            terms += ["NSAID", "non-steroidal anti-inflammatory"]
        elif key in ("penicillin", "macrolide", "tetracycline", "cephalosporin"):
            terms.append(key)
        elif key == "quinolone":
            terms += ["quinolone", "fluoroquinolone"]
    seen: list[str] = []
    for t in terms:
        if t and len(t) >= 4 and t.lower() not in [s.lower() for s in seen]:
            seen.append(t)
    return seen


class RxLensDDIEngine:
    """Consolidates medicines/prescriptions and checks drug-drug & patient-risk interactions."""

    # Original attribute name kept for compatibility.
    KNOWN_DDI_PAIRS = DDI_RULES

    def __init__(self, core_engine: Any | None = None) -> None:
        self.core = core_engine

    # ------------------------------------------------------------ text helpers
    def normalize_name(self, text: str) -> str:
        cleaned = re.sub(r"[^a-zA-Z0-9\s+-]", " ", (text or "").lower())
        cleaned = re.sub(r"\b\d+(?:\.\d+)?\s*(?:mg|ml|mcg|gm|g|iu|%)\b", " ", cleaned)
        cleaned = re.sub(r"\b(?:mg|ml|mcg|gm|g|iu)\b", " ", cleaned)
        return re.sub(r"\s+", " ", cleaned).strip()

    def extract_candidates_from_text(self, prescription_text: str) -> list[str]:
        """Medicine queries found in free prescription text (one per medicine line).

        Uses the shared prescription parser, so instruction lines are skipped and
        combination names such as 'Paracetamol + Caffeine' are kept together.
        Lines that cannot be recognised are NOT silently turned into medicines.
        """
        from rxlens_ocr import analyze_prescription_text

        if not prescription_text or not prescription_text.strip():
            return []
        resolver = self.core.resolve_product if self.core is not None else None
        analysis = analyze_prescription_text(prescription_text, resolver=resolver)
        results: list[str] = []
        for item in analysis["items"]:
            query = item["medicine_query"]
            if item.get("strength"):
                query = f"{query} {item['strength']}"
            results.append(query)
        # Unrecognised lines are still analysed (they will be reported as unknown),
        # but only if they look like a single word/name rather than a sentence.
        for item in analysis["uncertain_lines"]:
            if item["medicine_query"] and len(item["medicine_query"].split()) <= 3:
                results.append(item["medicine_query"])
        return results

    # -------------------------------------------------------------- resolving
    def resolve_medicine(self, query: str) -> dict[str, Any]:
        """Resolve one medicine. Keeps the original keys (input, normalized, matched,
        brand, generic, raw) and adds status / ingredients / route / review info."""
        q = (query or "").strip()
        parsed = parse_medicine_query(q)
        name_key = normalize_brand(parsed.get("name") or q)
        info: dict[str, Any] = {
            "input": q,
            "normalized": self.normalize_name(q),
            "matched": False,
            "status": "not_found",
            "brand": q,
            "generic": "",
            "ingredients": [],
            "strength": parsed.get("strength"),
            "dosage_form": None,
            "route": "systemic",
            "product_resolved": False,
            "needs_review": True,
            "confidence": 0.0,
            "reasons": [],
            "candidates": [],
            "raw": None,
        }
        if not name_key:
            info["reasons"].append("Empty medicine name.")
            return info

        if name_key in LIFESTYLE_EXPOSURES:
            info.update({
                "matched": True, "status": "lifestyle", "brand": LIFESTYLE_EXPOSURES[name_key],
                "generic": "alcohol", "ingredients": ["alcohol"], "needs_review": False,
                "confidence": 100.0,
            })
            info["reasons"].append("Recorded as a lifestyle exposure (drinking alcohol), not a medicine product.")
            return info

        if self.core is None:
            ingredients = split_ingredients(parsed.get("name") or q)
            info.update({"generic": " + ".join(ingredients), "ingredients": ingredients,
                         "status": "unverified"})
            info["reasons"].append("No medicine dataset loaded; name could not be verified.")
            return info

        res = self.core.resolve_product(q)
        info.update({
            "status": res["status"],
            "matched": bool(res["matched"]),
            "needs_review": bool(res["needs_review"]),
            "confidence": res["confidence"],
            "reasons": list(res["reasons"]),
            "candidates": res["candidates"],
            "product_resolved": res["product_resolved"],
            "variants": res.get("variants", []),
        })
        if res["matched"]:
            product = res.get("product") or {}
            info.update({
                # None when matched by generic name only (no specific brand product)
                "brand": res.get("brand"),
                "generic": res["generic"],
                "generic_display": res.get("generic_display"),
                "ingredients": res["ingredients"],
                "route": res.get("route") or "systemic",
                "strength": product.get("strength") or parsed.get("strength"),
                "dosage_form": product.get("dosage_form") or res.get("assumed_form"),
                "manufacturer": product.get("manufacturer"),
            })
            if product:
                info["raw"] = {
                    "brand name": product.get("brand_name"), "generic": product.get("generic"),
                    "strength": product.get("strength"), "dosage form": product.get("dosage_form"),
                    "manufacturer": product.get("manufacturer"),
                    "Package Size": product.get("package_size"),
                }
        return info

    def consolidate_medications(self, medications: list[str], prescription_text: str = "",
                                sources: list[str] | None = None) -> dict[str, Any]:
        """Resolve every input. Nothing is dropped: duplicates are reported, not removed."""
        inputs: list[tuple[str, str]] = []
        for i, m in enumerate(medications or []):
            if m and str(m).strip():
                src = sources[i] if sources and i < len(sources) else "medication_list"
                inputs.append((str(m).strip(), src))
        if prescription_text:
            inputs.extend((q, "prescription_text") for q in self.extract_candidates_from_text(prescription_text))

        consolidated = []
        for index, (text, source) in enumerate(inputs):
            resolved = self.resolve_medicine(text)
            resolved["entry_id"] = index
            resolved["source"] = source
            consolidated.append(resolved)
        return {"total_consolidated": len(consolidated), "medications": consolidated}

    # --------------------------------------------------------------- checks
    def _monograph(self, ingredient: str) -> dict | None:
        if self.core is None or not hasattr(self.core, "get_monograph"):
            return None
        return self.core.get_monograph(ingredient)

    def _rule_alerts(self, a: dict, b: dict, notes: list[str]) -> list[dict]:
        alerts = []
        for ia in a["ingredients"]:
            for ib in b["ingredients"]:
                if ia == ib:
                    continue
                rule = DDI_RULES.get(frozenset({ia, ib}))
                if not rule:
                    # e.g. metformin + "isopropyl alcohol": a different substance from
                    # drinking alcohol. Explain instead of silently skipping or alerting.
                    for (r1, r2) in (tuple(k) for k in DDI_RULES):
                        for x, y in ((ia, ib), (ib, ia)):
                            for rule_x, rule_y in ((r1, r2), (r2, r1)):
                                if x == rule_x and y != rule_y and contains_word(y, rule_y):
                                    notes.append(
                                        f"Rule {rule_x} + {rule_y} not applied to {x} + {y}: "
                                        f"'{y}' is a different substance from '{rule_y}' in the rule "
                                        "(e.g. an antiseptic, not a drink).")
                    continue
                local = [m for m in (a, b) if m.get("route") == "local"]
                if local:
                    names = ", ".join(m["input"] for m in local)
                    notes.append(
                        f"Rule {ia} + {ib} not applied: {names} is a local/topical preparation "
                        f"(the rule concerns systemic exposure). Verify with a pharmacist if unsure.")
                    continue
                alerts.append({
                    "pair": f"{ia} + {ib}",
                    "medicines": [a["input"], b["input"]],
                    "ingredients": [ia, ib],
                    "severity": SEVERITY_SCALE.get(rule["severity"], rule["severity"]),
                    "original_severity": rule["severity"],
                    "effect": rule["effect"],
                    "recommendation": rule["recommendation"],
                    "evidence_type": "structured_rule",
                    "source": RULE_SOURCE,
                    "why": f"'{a['input']}' contains {ia} and '{b['input']}' contains {ib}; "
                           "this pair is in the RxLens curated interaction rules.",
                    "uncertainty": "Curated project rule; severity not independently verified.",
                })
        return alerts

    def _monograph_mentions(self, a: dict, b: dict) -> tuple[list[dict], bool]:
        """Look for each drug's name/class inside the other's monograph interaction text."""
        mentions, missing_text = [], False
        for x, y in ((a, b), (b, a)):
            for ix in x["ingredients"]:
                mono = self._monograph(ix)
                text = (mono or {}).get("sections", {}).get("interaction", "")
                if not text:
                    missing_text = True
                    continue
                for iy in y["ingredients"]:
                    if iy == ix:
                        continue
                    for term in _search_terms(iy):
                        if contains_word(text, term):
                            mentions.append({
                                "medicines": [x["input"], y["input"]],
                                "ingredients": [ix, iy],
                                "matched_term": term,
                                "monograph": mono["generic_name"],
                                "section": "interaction",
                                "excerpt": " ".join(find_sentences(text, term)),
                                "monograph_link": mono.get("monograph_link"),
                                "severity": "Not graded",
                                "evidence_type": "monograph_text_mention",
                                "source": MONOGRAPH_SOURCE,
                                "why": f"The {mono['generic_name']} monograph mentions '{term}' "
                                       f"in its interaction section.",
                                "uncertainty": "Text mention only; severity is not stated in the dataset.",
                            })
                            break
        return mentions, missing_text

    def _duplicate_alerts(self, meds: list[dict]) -> list[dict]:
        alerts = []
        by_ingredient: dict[str, list[dict]] = {}
        for m in meds:
            for ing in set(m["ingredients"]):
                if ing != "alcohol":
                    by_ingredient.setdefault(ing, []).append(m)
        for ing, group in by_ingredient.items():
            if len(group) > 1:
                names = [g["input"] for g in group]
                combo = [g["input"] for g in group if len(g["ingredients"]) > 1]
                alerts.append({
                    "type": "same_active_ingredient",
                    "ingredient": ing,
                    "medicines": names,
                    "combination_products": combo,
                    "severity": "Requires review",
                    "message": (f"{len(group)} entries contain {ing}: {', '.join(names)}. "
                                "Taking them together may exceed the safe total daily dose."),
                    "evidence_type": "ingredient_overlap",
                    "source": "Ingredient comparison of the entered medicines (medicine.csv generics)",
                })
        # therapeutic duplication: different ingredients from the same class
        by_class: dict[str, list[tuple[dict, str]]] = {}
        for m in meds:
            for ing in m["ingredients"]:
                for cls in _class_of(ing):
                    by_class.setdefault(cls, []).append((m, ing))
        for cls, pairs in by_class.items():
            ingredients = {ing for _, ing in pairs}
            entries = {id(m): m for m, _ in pairs}
            if len(ingredients) > 1 and len(entries) > 1:
                names = [m["input"] for m in entries.values()]
                alerts.append({
                    "type": "same_drug_class",
                    "drug_class": ALLERGY_CLASSES[cls]["label"],
                    "ingredients": sorted(ingredients),
                    "medicines": names,
                    "severity": "Requires review",
                    "message": (f"Possible therapeutic duplication: {', '.join(sorted(ingredients))} "
                                f"are all {ALLERGY_CLASSES[cls]['label']}."),
                    "evidence_type": "class_membership",
                    "source": "RxLens drug-class membership table (rxlens_knowledge.py)",
                })
        return alerts

    def _allergy_alerts(self, meds: list[dict], allergies: list[str]) -> list[dict]:
        alerts = []
        for allergy_raw in allergies:
            allergy = normalize_ingredient(allergy_raw)
            if not allergy:
                continue
            allergy_classes = [k for k, c in ALLERGY_CLASSES.items()
                               if allergy == k or allergy in c["aliases"]]
            member_classes = [k for k, c in ALLERGY_CLASSES.items() if allergy in c["members"]]
            for med in meds:
                med_brand = normalize_brand(med.get("brand") or "")
                for ing in med["ingredients"]:
                    alert = None
                    if ing == allergy or (med_brand and med_brand == allergy):
                        alert = ("direct_ingredient", "High", "high",
                                 f"'{med['input']}' contains {ing}, which is recorded as an allergy.")
                    elif any(ing in ALLERGY_CLASSES[k]["members"] for k in allergy_classes):
                        k = next(k for k in allergy_classes if ing in ALLERGY_CLASSES[k]["members"])
                        alert = ("drug_class", "High", "high",
                                 f"{ing} ('{med['input']}') belongs to {ALLERGY_CLASSES[k]['label']}; "
                                 f"patient is allergic to {allergy_raw}.")
                    elif any(ing in ALLERGY_CLASSES[k]["members"] for k in member_classes):
                        k = next(k for k in member_classes if ing in ALLERGY_CLASSES[k]["members"])
                        alert = ("same_class_as_allergen", "High", "possible",
                                 f"{ing} ('{med['input']}') is in the same class "
                                 f"({ALLERGY_CLASSES[k]['label']}) as the recorded allergen {allergy_raw}.")
                    else:
                        cross = [k for k in allergy_classes + member_classes
                                 for c in ALLERGY_CLASSES[k]["cross_reactive"]
                                 if ing in ALLERGY_CLASSES[c]["members"]]
                        if cross:
                            alert = ("possible_cross_reactivity", "Moderate", "uncertain",
                                     f"{ing} ('{med['input']}') may cross-react with a {allergy_raw} "
                                     "allergy. Cross-reactivity is possible but not certain.")
                        else:
                            mono = self._monograph(ing) or {}
                            dclass = str(mono.get("drug_class") or "").lower()
                            for k in allergy_classes:
                                if any(w in dclass for w in ALLERGY_CLASSES[k]["dataset_class_keywords"]):
                                    alert = ("dataset_drug_class", "High", "possible",
                                             f"generic.csv lists {ing} under drug class "
                                             f"'{mono.get('drug_class')}', related to the {allergy_raw} allergy.")
                                    break
                    if alert:
                        match_type, severity, certainty, message = alert
                        alerts.append({
                            "medicine": med["input"],
                            "generic": med.get("generic"),
                            "ingredient": ing,
                            "allergy": allergy_raw,
                            "match_type": match_type,
                            "certainty": certainty,
                            "severity": SEVERITY_SCALE.get(severity, severity),
                            "message": message,
                            "evidence_type": "class_membership" if match_type != "direct_ingredient"
                            else "ingredient_match",
                            "source": "RxLens allergy class table (rxlens_knowledge.py)"
                            if match_type != "dataset_drug_class" else MONOGRAPH_SOURCE,
                        })
                        break
        return alerts

    def _condition_warnings(self, meds: list[dict], conditions: list[str],
                            gaps: list[str]) -> list[dict]:
        warnings = []
        for cond_raw in conditions:
            cond = cond_raw.strip().lower()
            if not cond:
                continue
            covered = False
            for rule in CONDITION_RULES:
                if any(k in cond for k in rule["condition_keywords"]):
                    covered = True
                    for med in meds:
                        for ing in med["ingredients"]:
                            if ing in rule["ingredients"]:
                                warnings.append({
                                    "condition": cond_raw,
                                    "medicine": med["input"],
                                    "generic": ing,
                                    "severity": SEVERITY_SCALE.get(rule["severity"], rule["severity"]),
                                    "original_severity": rule["severity"],
                                    "message": rule["message"].format(ingredient=ing),
                                    "evidence_type": "structured_rule",
                                    "source": RULE_SOURCE,
                                })
            terms: list[str] = []
            for key, syns in CONDITION_SYNONYMS.items():
                if key in cond:
                    terms += syns
            if not terms and len(cond) >= 4:
                terms = [cond]
            if terms:
                covered = True
            for med in meds:
                for ing in med["ingredients"]:
                    if any(w["condition"] == cond_raw and w["generic"] == ing for w in warnings):
                        continue
                    mono = self._monograph(ing) or {}
                    text = mono.get("sections", {}).get("contraindications", "")
                    hit = next((t for t in terms if contains_word(text, t)), None)
                    if hit:
                        warnings.append({
                            "condition": cond_raw,
                            "medicine": med["input"],
                            "generic": ing,
                            "severity": "Not graded",
                            "message": f"The {mono.get('generic_name')} contraindication text mentions '{hit}'. Review before use.",
                            "excerpt": " ".join(find_sentences(text, hit)),
                            "monograph_link": mono.get("monograph_link"),
                            "evidence_type": "contraindication_text",
                            "source": MONOGRAPH_SOURCE,
                        })
            if not covered:
                gaps.append(f"Condition '{cond_raw}' could not be screened (no rule or search term).")
        return warnings

    def check_interactions(self, medications: list[str], prescription_text: str = "",
                           allergies: list[str] | None = None, conditions: list[str] | None = None,
                           sources: list[str] | None = None) -> dict[str, Any]:
        cons = self.consolidate_medications(medications, prescription_text, sources=sources)
        items = cons["medications"]
        known = [m for m in items if m["matched"]]
        unknown = [m for m in items if not m["matched"]]
        gaps: list[str] = []
        rule_notes: list[str] = []

        ddi_alerts: list[dict] = []
        mentions: list[dict] = []
        pair_results: list[dict] = []
        for a, b in combinations(items, 2):
            pair = {"medicines": [a["input"], b["input"]]}
            if not a["matched"] or not b["matched"]:
                pair.update(status=UNKNOWN_MEDICINE, label=STATE_LABELS[UNKNOWN_MEDICINE])
                pair_results.append(pair)
                continue
            rules = self._rule_alerts(a, b, rule_notes)
            found, missing_text = self._monograph_mentions(a, b)
            ddi_alerts.extend(rules)
            mentions.extend(found)
            if rules:
                status = KNOWN_INTERACTION
            elif found:
                status = MONOGRAPH_MENTION
            elif missing_text:
                status = INSUFFICIENT_EVIDENCE
            else:
                status = NO_INTERACTION_FOUND
            pair.update(status=status, label=STATE_LABELS[status])
            pair_results.append(pair)

        duplicates = self._duplicate_alerts(known)
        allergy_list = [a for a in (allergies or []) if a and a.strip()]
        condition_list = [c for c in (conditions or []) if c and c.strip()]
        if not allergy_list:
            gaps.append("No allergies are recorded; allergy screening could not be performed.")
        if not condition_list:
            gaps.append("No medical conditions are recorded; condition screening could not be performed.")
        allergy_alerts = self._allergy_alerts(known, allergy_list)
        condition_warnings = self._condition_warnings(known, condition_list, gaps)
        for m in unknown:
            gaps.append(f"'{m['input']}' could not be identified; it was not checked for interactions.")
        for m in known:
            if m["needs_review"]:
                reason = m["reasons"][0] if m.get("reasons") else f"match status: {m['status']}"
                gaps.append(f"'{m['input']}' needs confirmation: {reason}")
        if len(items) < 2:
            gaps.append("Fewer than two medicines were provided; no drug-drug pairs to check.")

        if ddi_alerts:
            overall = KNOWN_INTERACTION
        elif mentions:
            overall = MONOGRAPH_MENTION
        elif unknown:
            overall = UNKNOWN_MEDICINE
        elif any(p["status"] == INSUFFICIENT_EVIDENCE for p in pair_results):
            overall = INSUFFICIENT_EVIDENCE
        else:
            overall = NO_INTERACTION_FOUND

        has_findings = bool(ddi_alerts or mentions or duplicates or allergy_alerts or condition_warnings)
        return {
            "consolidated_medications": items,
            "ddi_alerts": ddi_alerts,
            "monograph_mentions": mentions,
            "duplicate_therapy_alerts": duplicates,
            "allergy_alerts": allergy_alerts,
            "condition_warnings": condition_warnings,
            "pair_results": pair_results,
            "rule_notes": rule_notes,
            "unknown_medicines": [m["input"] for m in unknown],
            "information_gaps": gaps,
            "overall_status": overall,
            "overall_label": STATE_LABELS[overall],
            # True when anything needs attention, including unidentified medicines.
            "has_risk": has_findings or bool(unknown),
            "requires_professional_verification": True,
            "is_confirmed_safe": False,  # this tool never confirms safety
            "disclaimer": MEDICAL_DISCLAIMER,
        }
