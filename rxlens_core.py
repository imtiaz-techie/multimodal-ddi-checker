"""RxLens medicine catalog engine.

Loads the Bangladeshi medicine catalog (medicine.csv) and the generic monographs
(generic.csv) and answers three questions:

1. Which product / generic does a user's text refer to?   -> resolve_product()
2. Which products are clinically equivalent and cheaper?  -> get_alternatives()
3. What does the monograph say about a generic?           -> get_generic_safety_info()

Design rules (patient safety):
* A product is only "resolved" when brand, strength and dosage form identify one
  catalog variant. Otherwise the caller gets the list of variants to choose from.
* Fuzzy (misspelling) matches always carry needs_review=True.
* Alternatives must have the same active ingredient(s), strength and dosage form.
* Prices are read from the dataset; a missing price stays missing.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd
from rapidfuzz import fuzz, process

from rxlens_text import (
    clean_html,
    form_family,
    normalize_brand,
    normalize_strength,
    parse_medicine_query,
    parse_package_prices,
    route_for_form,
    split_ingredients,
    strength_numbers,
)

PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_MEDICINE_CSV = PROJECT_ROOT / "medicine.csv" / "medicine.csv"
DEFAULT_GENERIC_CSV = PROJECT_ROOT / "generic.csv" / "generic.csv"

DATASET_SOURCE = "medicine.csv (local Bangladeshi brand catalog bundled with RxLens)"
MONOGRAPH_SOURCE = "generic.csv (generic monographs bundled with RxLens)"

# Fuzzy matching thresholds (rapidfuzz.fuzz.ratio, 0-100).
FUZZY_ACCEPT = 85        # at or above: accepted, but flagged for review
FUZZY_SUGGEST = 65       # at or above: offered as a suggestion only
FUZZY_MARGIN = 4         # top hit must beat a *different* drug by this much
MIN_FUZZY_LENGTH = 4     # never fuzzy-match very short words like "ace"

MONOGRAPH_SECTIONS = {
    "interaction": "interaction description",
    "contraindications": "contraindications description",
    "precautions": "precautions description",
    "side_effects": "side effects description",
    "pregnancy_lactation": "pregnancy and lactation description",
}


def resolve_dataset_path(path: str | Path | None, default: Path) -> Path:
    """Accept a file, a folder containing the CSV, a relative path, or None."""
    if path is None or str(path).strip() == "":
        return default
    p = Path(path)
    if not p.is_absolute() and not p.exists():
        p = PROJECT_ROOT / p
    if p.is_dir():
        p = p / default.name
    return p


def _safe(value: Any) -> Any:
    """Convert pandas NaN to None for JSON-friendly output."""
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(value, "item") and not isinstance(value, (str, bytes)):
        try:
            return value.item()  # numpy scalar -> plain Python number
        except (AttributeError, ValueError):
            return value
    return value


class RxLensMedicineEngine:
    def __init__(self, medicine_csv_path: str | Path | None = None,
                 generic_csv_path: str | Path | None = None):
        med_path = resolve_dataset_path(medicine_csv_path, DEFAULT_MEDICINE_CSV)
        self.med_df = pd.read_csv(med_path, encoding="utf-8", encoding_errors="replace")
        gen_path = resolve_dataset_path(generic_csv_path, DEFAULT_GENERIC_CSV)
        self.gen_df = (
            pd.read_csv(gen_path, encoding="utf-8", encoding_errors="replace")
            if gen_path.exists() else None
        )
        self._prepare_medicines()
        self._prepare_generics()

    # ------------------------------------------------------------------ setup
    def _prepare_medicines(self) -> None:
        df = self.med_df
        for col in ["brand name", "generic", "strength", "dosage form", "manufacturer", "Package Size"]:
            if col in df.columns:
                df[f"{col}_norm"] = df[col].fillna("").astype(str).str.strip().str.lower()
            else:
                df[col] = ""
                df[f"{col}_norm"] = ""

        df["brand_key"] = df["brand name"].fillna("").astype(str).map(normalize_brand)
        df["ingredients"] = df["generic"].fillna("").astype(str).map(lambda g: tuple(split_ingredients(g)))
        df["ingredient_key"] = df["ingredients"].map(lambda t: " + ".join(sorted(t)))
        df["strength_key"] = df["strength"].fillna("").astype(str).map(normalize_strength)
        df["form_family"] = df["dosage form"].fillna("").astype(str).map(form_family)
        df["route"] = [route_for_form(f, g) for f, g in zip(df["dosage form"].fillna(""), df["generic"].fillna(""))]

        container = df["package container"] if "package container" in df.columns else pd.Series("", index=df.index)
        prices = container.fillna("").astype(str).map(parse_package_prices)
        df["unit_price"] = prices.map(lambda p: p["unit_price"])
        df["unit_basis"] = prices.map(lambda p: p["unit_basis"])
        df["package_price"] = prices.map(lambda p: p["package_price"])
        df["package_label"] = prices.map(lambda p: p["package_label"])
        df["price_options"] = prices.map(lambda p: p["package_options"])
        # Backwards compatible column: now the normalized unit price (was: pack price).
        df["extracted_price"] = df["unit_price"]

        self._brand_rows: dict[str, list[int]] = {}
        for idx, key in df["brand_key"].items():
            if key:
                self._brand_rows.setdefault(key, []).append(idx)
        self._generic_rows: dict[str, list[int]] = {}
        for idx, key in df["ingredient_key"].items():
            if key:
                self._generic_rows.setdefault(key, []).append(idx)
        # display name for each generic key
        self._generic_display = (
            df.drop_duplicates("ingredient_key").set_index("ingredient_key")["generic"].to_dict()
        )
        self._choices = list(self._brand_rows.keys())
        self._choice_kind = ["brand"] * len(self._choices)
        for key in self._generic_rows:
            if key not in self._brand_rows:
                self._choices.append(key)
                self._choice_kind.append("generic")

    def _prepare_generics(self) -> None:
        self._monograph_by_name: dict[str, int] = {}
        self._monograph_by_ingredient: dict[str, int] = {}
        if self.gen_df is None:
            return
        g = self.gen_df
        if "generic name" not in g.columns:
            return
        g["generic_name_norm"] = g["generic name"].fillna("").astype(str).str.strip().str.lower()
        g["ingredient_key"] = g["generic name"].fillna("").astype(str).map(
            lambda n: " + ".join(sorted(split_ingredients(n))))
        for idx, row in g.iterrows():
            self._monograph_by_name.setdefault(row["generic_name_norm"], idx)
            key = row["ingredient_key"]
            if not key:
                continue
            current = self._monograph_by_ingredient.get(key)
            # prefer the plain monograph over "(Ophthalmic)", "(MUPS tablet)" variants
            if current is None or ("(" in str(g.at[current, "generic name"]) and "(" not in str(row["generic name"])):
                self._monograph_by_ingredient[key] = idx

    # --------------------------------------------------------------- helpers
    @staticmethod
    def _extract_price_number(text: str) -> float | None:
        """Kept for backwards compatibility. Returns the first taka amount in text."""
        match = re.search(r"(?:tk\.?|bdt|৳|price[:\s]*)\s*(\d{1,3}(?:,\d{3})+\.\d+|\d+(?:\.\d+)?)",
                          str(text or "").lower())
        if match:
            try:
                return float(match.group(1).replace(",", ""))
            except ValueError:
                return None
        return None

    def _row_summary(self, idx: int) -> dict[str, Any]:
        row = self.med_df.loc[idx]
        return {
            "brand_id": _safe(row.get("brand id")),
            "brand_name": _safe(row.get("brand name")),
            "type": _safe(row.get("type")),
            "generic": _safe(row.get("generic")),
            "ingredients": list(row["ingredients"]),
            "strength": _safe(row.get("strength")),
            "dosage_form": _safe(row.get("dosage form")),
            "form_family": row["form_family"],
            "route": row["route"],
            "manufacturer": _safe(row.get("manufacturer")),
            "package_container": _safe(row.get("package container")),
            "package_size": _safe(row.get("Package Size")),
            "package_label": _safe(row["package_label"]),
            "package_price": _safe(row["package_price"]),
            "unit_price": _safe(row["unit_price"]),
            "unit_basis": _safe(row["unit_basis"]),
            "price_options": row["price_options"],
            "price_available": _safe(row["unit_price"]) is not None,
            "source": f"{DATASET_SOURCE}, brand id {_safe(row.get('brand id'))}",
        }

    def _fuzzy(self, name_key: str) -> list[tuple[str, float, str]]:
        hits = process.extract(name_key, self._choices, scorer=fuzz.ratio, limit=8)
        return [(choice, float(score), self._choice_kind[i]) for choice, score, i in hits]

    def _rows_for(self, key: str, kind: str) -> list[int]:
        return self._brand_rows.get(key, []) if kind == "brand" else self._generic_rows.get(key, [])

    def _generic_of(self, key: str, kind: str) -> str:
        rows = self._rows_for(key, kind)
        return self.med_df.loc[rows[0], "ingredient_key"] if rows else ""

    # ------------------------------------------------------------ resolution
    def resolve_product(self, query: str, strength: str | None = None,
                        dosage_form: str | None = None) -> dict[str, Any]:
        """Resolve free text (brand or generic, optional strength/form) to the catalog.

        status values:
          exact      brand name found exactly
          generic    generic / ingredient name found exactly
          fuzzy      probable misspelling, accepted but needs_review=True
          ambiguous  several possible drugs; nothing chosen
          not_found  nothing similar enough
        product_resolved is True only when a single catalog variant was identified.
        """
        parsed = parse_medicine_query(query or "")
        if strength:
            parsed["strength"] = strength
        form_hint = form_family(dosage_form) if dosage_form else parsed.get("form_hint")

        result: dict[str, Any] = {
            "query": query,
            "parsed": parsed,
            "status": "not_found",
            "matched": False,
            "needs_review": True,
            "confidence": 0.0,
            "match_kind": None,
            "matched_name": None,
            "brand": None,
            "generic": None,
            "ingredients": [],
            "product_resolved": False,
            "product": None,
            "variants": [],
            "candidates": [],
            "reasons": [],
        }
        name = parsed.get("name") or ""
        name_key = normalize_brand(name)
        full_key = normalize_brand(parsed.get("name_with_form") or "")
        if not name_key:
            result["reasons"].append("No medicine name found in the text.")
            return result

        # 1) exact brand (also try the text *with* a trailing form word: brand names like "X Gel")
        kind, key, score = None, None, 0.0
        for candidate in (full_key, name_key):
            if candidate and candidate in self._brand_rows:
                kind, key, score = "brand", candidate, 100.0
                if candidate == full_key:
                    form_hint = None
                break
        # 2) exact generic / ingredient name
        if kind is None:
            ing_key = " + ".join(sorted(split_ingredients(name)))
            if ing_key in self._generic_rows:
                kind, key, score = "generic", ing_key, 100.0
        # 3) fuzzy (misspellings)
        if kind is None:
            if len(name_key) < MIN_FUZZY_LENGTH:
                result["reasons"].append(f"'{name}' is too short to guess safely; please check the spelling.")
                return result
            hits = self._fuzzy(name_key)
            # If a strength was written, candidates that actually exist in that strength come
            # first ("prosen 50mg" -> Prosan 50 mg, not Rosen, which has no 50 mg product).
            q_strength = parsed.get("strength")
            if q_strength:
                s_key = normalize_strength(q_strength)
                s_nums = strength_numbers(q_strength)

                def has_strength(choice: str, kind: str) -> bool:
                    for i in self._rows_for(choice, kind):
                        row_s = str(self.med_df.at[i, "strength"])
                        if self.med_df.at[i, "strength_key"] == s_key or strength_numbers(row_s)[:len(s_nums)] == s_nums:
                            return True
                    return False

                corroborated = [h for h in hits if h[1] >= FUZZY_SUGGEST and has_strength(h[0], h[2])]
            else:
                corroborated = []
            # Candidates that exist in the written strength are ranked first and need a
            # slightly lower similarity (80 %), because the strength confirms them.
            # Only other candidates in that strength count as rivals.
            if corroborated:
                hits = corroborated
                accept_at = FUZZY_ACCEPT - 5
            else:
                accept_at = FUZZY_ACCEPT
            suggestions = []
            for choice, s, k in hits:
                if s >= FUZZY_SUGGEST:
                    suggestions.append({"name": choice, "kind": k, "score": round(s, 1),
                                        "generic": self._generic_display.get(self._generic_of(choice, k))})
            result["candidates"] = suggestions[:5]
            if hits and hits[0][1] >= accept_at:
                top_choice, top_score, top_kind = hits[0]
                top_generic = self._generic_of(top_choice, top_kind)
                rival = next((h for h in hits[1:] if self._generic_of(h[0], h[2]) != top_generic), None)
                if rival is None or top_score - rival[1] >= FUZZY_MARGIN:
                    kind, key, score = top_kind, top_choice, top_score
                    result["reasons"].append(
                        f"'{name}' was not found exactly; closest match '{top_choice}' "
                        f"({top_score:.0f}% similar). Please confirm.")
                else:
                    result["status"] = "ambiguous"
                    result["reasons"].append(
                        f"'{name}' is similar to several different medicines; please choose one.")
                    return result
            else:
                if suggestions:
                    result["status"] = "ambiguous"
                    result["reasons"].append(f"'{name}' was not recognised. Did you mean one of the suggestions?")
                else:
                    result["reasons"].append(f"'{name}' was not found in the medicine dataset.")
                return result

        rows = self._rows_for(key, kind)
        result.update({
            "match_kind": kind,
            "matched_name": key,
            "confidence": round(score, 1),
            "status": "exact" if (kind == "brand" and score == 100) else ("generic" if score == 100 else "fuzzy"),
        })
        self._select_variant(result, rows, parsed, form_hint)
        return result

    def _select_variant(self, result: dict[str, Any], rows: list[int], parsed: dict[str, Any],
                        form_hint: str | None) -> None:
        df = self.med_df
        remaining = list(rows)
        q_strength = parsed.get("strength")
        q_number = parsed.get("strength_number")

        if q_strength:
            key = normalize_strength(q_strength)
            nums = strength_numbers(q_strength)
            exact = [i for i in remaining if df.at[i, "strength_key"] == key]
            loose = [i for i in remaining
                     if strength_numbers(df.at[i, "strength"] if isinstance(df.at[i, "strength"], str) else "")[:len(nums)] == nums
                     and df.at[i, "strength_key"].startswith(key.split("/")[0])]
            if exact or loose:
                remaining = exact or loose
            else:
                result["reasons"].append(
                    f"Strength '{q_strength}' does not exist for this medicine in the dataset.")
                result["strength_mismatch"] = True
        elif q_number:
            numeric = [i for i in remaining if strength_numbers(str(df.at[i, "strength"]))[:1] == [q_number]]
            if numeric:
                remaining = numeric

        if form_hint:
            by_form = [i for i in remaining if df.at[i, "form_family"] == form_hint]
            if by_form:
                remaining = by_form
            else:
                result["reasons"].append(f"No '{form_hint}' form found for this medicine; form not used.")

        # unique variants by (ingredients, strength, form)
        variants: dict[tuple, int] = {}
        for i in remaining:
            vkey = (df.at[i, "ingredient_key"], df.at[i, "strength_key"], str(df.at[i, "dosage form"]))
            variants.setdefault(vkey, i)
        generics = {v[0] for v in variants}

        all_variants: dict[tuple, int] = {}
        for i in rows:
            vkey = (df.at[i, "ingredient_key"], df.at[i, "strength_key"], str(df.at[i, "dosage form"]))
            all_variants.setdefault(vkey, i)
        result["variants"] = [
            {"brand_name": _safe(df.at[i, "brand name"]), "generic": _safe(df.at[i, "generic"]),
             "strength": _safe(df.at[i, "strength"]), "dosage_form": _safe(df.at[i, "dosage form"])}
            for i in list(all_variants.values())[:40]
        ]

        if len(generics) > 1:
            result["status"] = "ambiguous"
            result["matched"] = False
            result["reasons"].append("This name maps to more than one active ingredient; please choose a variant.")
            return

        first = next(iter(variants.values())) if variants else rows[0]
        ingredients = list(df.at[first, "ingredients"])
        result["matched"] = True
        result["generic"] = " + ".join(ingredients)
        result["generic_display"] = _safe(df.at[first, "generic"])
        result["ingredients"] = ingredients
        result["brand"] = _safe(df.at[first, "brand name"]) if result["match_kind"] == "brand" else None
        result["route"] = df.at[first, "route"]
        result["needs_review"] = result["status"] == "fuzzy" or bool(result.get("strength_mismatch"))

        if len(variants) == 1 and not result.get("strength_mismatch"):
            idx = next(iter(variants.values()))
            if result["match_kind"] == "brand":
                result["product_resolved"] = True
                result["product"] = self._row_summary(idx)
                result["route"] = df.at[idx, "route"]
        elif variants and not result.get("strength_mismatch") and result["match_kind"] == "brand":
            # Strength given but form not: if exactly one oral tablet/capsule variant exists,
            # assume it - and say so - because that is the usual meaning of "Napa 500mg".
            oral_solid = [i for k, i in variants.items() if df.at[i, "form_family"] in ("tablet", "capsule")]
            if (q_strength or q_number) and not form_hint and len(oral_solid) == 1:
                idx = oral_solid[0]
                result["product_resolved"] = True
                result["product"] = self._row_summary(idx)
                result["route"] = df.at[idx, "route"]
                result["assumed_form"] = str(df.at[idx, "dosage form"])
                result["needs_review"] = True
                result["reasons"].append(
                    f"Dosage form was not given; assumed '{df.at[idx, 'dosage form']}' "
                    "(the only tablet/capsule at this strength). Please confirm.")
            else:
                result["reasons"].append(
                    f"{len(variants)} product variants match; choose strength and dosage form "
                    "to compare prices or alternatives.")
        if result["match_kind"] == "generic" and not result["brand"]:
            result["reasons"].append("Matched by generic name (no specific brand product).")

    # ------------------------------------------------------ compatibility API
    def match_brand(self, query: str, threshold: int = 75) -> dict | None:
        """Old API: return one product dict, or None when no single product is identified."""
        res = self.resolve_product(query)
        if not res["matched"] or not res["product_resolved"] or res["confidence"] < threshold:
            return None
        p = res["product"]
        return {
            "query": query,
            "matched_brand": p["brand_name"],
            "type": p["type"],
            "generic": p["generic"],
            "strength": p["strength"],
            "dosage_form": p["dosage_form"],
            "manufacturer": p["manufacturer"],
            "package_size": p["package_size"],
            "extracted_price": p["unit_price"],
            "unit_basis": p["unit_basis"],
            "confidence": res["confidence"],
            "needs_review": res["needs_review"],
        }

    # ------------------------------------------------------------ monographs
    def _monograph_index(self, generic_name: str) -> int | None:
        if self.gen_df is None or not generic_name:
            return None
        g_norm = str(generic_name).strip().lower()
        if g_norm in self._monograph_by_name:
            return self._monograph_by_name[g_norm]
        key = " + ".join(sorted(split_ingredients(generic_name)))
        return self._monograph_by_ingredient.get(key)

    def get_generic_safety_info(self, generic_name: str) -> dict | None:
        """Monograph fields for an exact generic / ingredient name (no substring guessing)."""
        idx = self._monograph_index(generic_name)
        if idx is None:
            return None
        row = self.gen_df.loc[idx]
        return {
            "generic_name": _safe(row.get("generic name")),
            "drug_class": _safe(row.get("drug class")),
            "interaction_description": _safe(row.get("interaction description")),
            "contraindications_description": _safe(row.get("contraindications description")),
            "monograph_link": _safe(row.get("monograph link")),
        }

    @lru_cache(maxsize=4096)
    def get_monograph(self, generic_name: str) -> dict | None:
        """Cleaned (plain-text) monograph sections for one generic / ingredient."""
        idx = self._monograph_index(generic_name)
        if idx is None:
            return None
        row = self.gen_df.loc[idx]
        sections = {name: clean_html(row.get(col)) for name, col in MONOGRAPH_SECTIONS.items()}
        return {
            "generic_name": _safe(row.get("generic name")),
            "drug_class": _safe(row.get("drug class")),
            "monograph_link": _safe(row.get("monograph link")),
            "sections": sections,
            "source": MONOGRAPH_SOURCE,
        }

    def get_ingredient_monographs(self, ingredients: list[str]) -> dict[str, dict | None]:
        return {ing: self.get_monograph(ing) for ing in ingredients}

    # ----------------------------------------------------------------- search
    def search_medicines(self, query: str = "", strength: str | None = None,
                         dosage_form: str | None = None, limit: int = 25) -> list[dict[str, Any]]:
        """Search by brand or generic name, optionally filtered by strength and dosage form."""
        df = self.med_df
        mask = pd.Series(True, index=df.index)
        q = normalize_brand(query)
        if q:
            ing = " ".join(split_ingredients(query))
            mask &= (df["brand_key"].str.startswith(q) | df["ingredient_key"].str.contains(re.escape(ing or q), regex=True))
        if strength:
            mask &= df["strength_key"] == normalize_strength(strength)
        if dosage_form:
            fam = form_family(dosage_form)
            mask &= (df["form_family"] == fam) | (df["dosage form_norm"] == dosage_form.strip().lower())
        hits = df[mask]
        if q:
            hits = hits.assign(_exact=(hits["brand_key"] == q).astype(int)).sort_values(
                ["_exact", "brand name"], ascending=[False, True])
        return [self._row_summary(i) for i in hits.index[:limit]]

    # ----------------------------------------------------------- alternatives
    def get_alternatives(self, query: str, limit: int = 5, strength: str | None = None,
                         dosage_form: str | None = None) -> dict[str, Any]:
        """Clinically constrained alternatives, cheapest first.

        Eligible = same active ingredient set + same strength + same dosage form
                   + same product type (allopathic/herbal), different brand.
        """
        resolved = self.resolve_product(query, strength=strength, dosage_form=dosage_form)
        report: dict[str, Any] = {
            "query": query,
            "status": "ok",
            "message": "",
            "target": None,
            "resolution": {k: resolved[k] for k in ("status", "confidence", "needs_review", "reasons",
                                                     "variants", "candidates")},
            "alternatives": [],
            "eligible_count": 0,
            "criteria": ["same active ingredient(s)", "same strength", "same dosage form",
                         "same product type"],
            "source": DATASET_SOURCE,
        }
        if not resolved["matched"]:
            report["status"] = "unresolved"
            report["message"] = "Medicine not identified; alternatives are not shown for unidentified medicines."
            return report
        if not resolved["product_resolved"]:
            report["status"] = "needs_variant"
            report["message"] = ("Several strengths / dosage forms exist. Choose the exact product first; "
                                 "alternatives are only compared for an exact product.")
            return report

        target = resolved["product"]
        report["target"] = target
        df = self.med_df
        t_row = df[df["brand id"] == target["brand_id"]].iloc[0]
        mask = (
            (df["ingredient_key"] == t_row["ingredient_key"])
            & (df["strength_key"] == t_row["strength_key"])
            & (df["dosage form_norm"] == t_row["dosage form_norm"])
            & (df["type"].fillna("") == (t_row.get("type") if isinstance(t_row.get("type"), str) else ""))
            & (df["brand_key"] != t_row["brand_key"])
        )
        candidates = df[mask]
        report["eligible_count"] = int(len(candidates))
        t_price, t_basis = target["unit_price"], target["unit_basis"]

        def sort_key(i: int) -> tuple:
            price = _safe(df.at[i, "unit_price"])
            comparable = price is not None and df.at[i, "unit_basis"] == t_basis
            return (0 if comparable else (1 if price is not None else 2), price if price is not None else 0.0,
                    str(df.at[i, "brand name"]))

        ordered = sorted(candidates.index, key=sort_key)
        alts = []
        for i in ordered[:limit]:
            item = self._row_summary(i)
            comparable = (item["unit_price"] is not None and t_price is not None
                          and item["unit_basis"] == t_basis)
            item["price_comparable"] = comparable
            item["savings_vs_target_pct"] = (
                round((t_price - item["unit_price"]) / t_price * 100, 1) if comparable and t_price else None
            )
            item["savings_vs_matched_pct"] = item["savings_vs_target_pct"]  # old field name
            item["extracted_price"] = item["unit_price"]  # old field name
            if item["unit_price"] is None:
                item["price_note"] = "Price unavailable in dataset"
            elif not comparable:
                item["price_note"] = f"Priced {item['unit_basis']}; not directly comparable to target ({t_basis})"
            alts.append(item)
        report["alternatives"] = alts
        if not alts:
            report["message"] = "No other brand with the same ingredient, strength and dosage form was found."
        return report

    def find_equivalent_alternatives(self, brand_query: str, limit: int = 5) -> list[dict]:
        """Old API kept for compatibility: list form of get_alternatives()."""
        return self.get_alternatives(brand_query, limit=limit)["alternatives"]
