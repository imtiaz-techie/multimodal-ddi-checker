"""Shared text normalization helpers for RxLens AI.

Every module that has to understand medicine text (catalog matching, prescription
parsing, DDI checking, price comparison) uses these helpers so that the same input
is always interpreted the same way.

Nothing in this module talks to the datasets; it only transforms strings.
"""

from __future__ import annotations

import html
import re
from typing import Any

# ---------------------------------------------------------------------------
# Generic / ingredient normalization
# ---------------------------------------------------------------------------

# Salt / hydrate words that are stripped from the END of an ingredient name so that
# "Warfarin Sodium" and "Warfarin" compare as the same active moiety.
# Only trailing words are removed, and never the last remaining word, so
# "Sodium Chloride" or "Calcium Carbonate" stay intact.
SALT_WORDS = {
    "sodium", "potassium", "calcium", "magnesium", "disodium",
    "hydrochloride", "dihydrochloride", "hcl", "hydrobromide",
    "trihydrate", "dihydrate", "monohydrate", "hemihydrate", "sesquihydrate", "anhydrous",
    "bisulphate", "bisulfate", "sulphate", "sulfate",
    "besilate", "besylate", "maleate", "fumarate", "tartrate", "bitartrate", "citrate",
    "mesylate", "mesilate", "succinate", "phosphate", "acetate", "propionate",
    "dipropionate", "valerate", "bromide", "nitrate", "lactate", "gluconate",
    "hyclate", "estolate", "stearate", "ethylsuccinate", "xinafoate", "furoate",
    "pamoate", "embonate", "malate", "tromethamine", "olamine", "medoxomil", "cilexetil",
}

# Well-known international synonyms. Kept deliberately small and factual.
INGREDIENT_SYNONYMS = {
    "acetaminophen": "paracetamol",
    "acetylsalicylic acid": "aspirin",
    "salicylic acid acetate": "aspirin",
    "ethanol": "alcohol",
    "ethyl alcohol": "alcohol",
    "phenoxymethyl penicillin": "phenoxymethylpenicillin",
    "penicillin v": "phenoxymethylpenicillin",
    "benzyl penicillin": "benzylpenicillin",
    "penicillin g": "benzylpenicillin",
}

_BRACKETS = re.compile(r"[\(\[][^\)\]]*[\)\]]")
_NON_WORD = re.compile(r"[^a-z0-9+\-\s]")
_SPACES = re.compile(r"\s+")


def clean_spaces(text: str) -> str:
    return _SPACES.sub(" ", text or "").strip()


def normalize_ingredient(name: str) -> str:
    """Return the base active-ingredient name, e.g. 'Warfarin Sodium' -> 'warfarin'."""
    text = (name or "").lower()
    text = _BRACKETS.sub(" ", text)
    text = _NON_WORD.sub(" ", text.replace("-", " "))
    text = clean_spaces(text)
    if text in INGREDIENT_SYNONYMS:
        return INGREDIENT_SYNONYMS[text]
    words = text.split()
    while len(words) > 1 and words[-1] in SALT_WORDS:
        words.pop()
    base = " ".join(words)
    return INGREDIENT_SYNONYMS.get(base, base)


def split_ingredients(generic: str) -> list[str]:
    """Split a (possibly combination) generic name into normalized base ingredients.

    'Paracetamol + Caffeine' -> ['paracetamol', 'caffeine']
    """
    if not generic:
        return []
    text = _BRACKETS.sub(" ", str(generic))
    parts = [normalize_ingredient(p) for p in re.split(r"\s*\+\s*|\s+and\s+|\s*,\s*", text)]
    seen: list[str] = []
    for p in parts:
        if p and p not in seen:
            seen.append(p)
    return seen


def generic_route_hint(generic: str) -> str | None:
    """Detect a local (non-systemic) preparation from markers inside the generic name."""
    g = (generic or "").lower()
    for marker in ("(topical", "(ophthalmic", "(eye", "(ear", "(nasal", "(vaginal", "(dental"):
        if marker in g:
            return "local"
    return None


# ---------------------------------------------------------------------------
# Brand text normalization
# ---------------------------------------------------------------------------

def normalize_brand(text: str) -> str:
    """Lowercase, drop punctuation (except +), treat hyphens as spaces, collapse spaces.

    'Cardizem-SR' and 'Cardizem SR' (as handwritten / OCR'd) give the same key.
    """
    t = (text or "").lower().replace("’", "'").replace("-", " ")
    t = re.sub(r"[^a-z0-9+\s]", " ", t)
    return clean_spaces(t)


# ---------------------------------------------------------------------------
# Strength normalization
# ---------------------------------------------------------------------------

_UNIT_ALIASES = {
    "gm": "g", "gms": "g", "grams": "g", "gram": "g",
    "mgs": "mg", "milligram": "mg", "milligrams": "mg",
    "µg": "mcg", "ug": "mcg", "microgram": "mcg", "micrograms": "mcg",
    "mls": "ml", "millilitre": "ml", "milliliter": "ml",
    "iu": "iu", "units": "iu",
}

STRENGTH_UNIT = r"(?:mg|mcg|µg|ug|gm|g|ml|iu|%)"

# One strength token, optionally per-volume: "500 mg", "4 mg/5 ml", "0.05%", "40 mg/vial"
STRENGTH_TOKEN = (
    rf"\d+(?:\.\d+)?\s*{STRENGTH_UNIT}"
    rf"(?:\s*/\s*(?:\d+(?:\.\d+)?\s*)?(?:ml|mg|g|gm|vial|puff|spray|dose|tab|tablet|sachet|actuation))?"
)
# Combination strengths: "500 mg+65 mg", "(10 mg+30 mg)/5 ml"
STRENGTH_PATTERN = re.compile(
    rf"\(?{STRENGTH_TOKEN}(?:\s*\+\s*{STRENGTH_TOKEN})*\)?(?:\s*/\s*\d+(?:\.\d+)?\s*(?:ml|g|gm))?",
    re.IGNORECASE,
)


def _num(text: str) -> str:
    try:
        value = float(text)
    except ValueError:
        return text
    return f"{value:g}"


def normalize_strength(strength: str) -> str:
    """Canonical strength text used for equality comparison.

    '500 mg' -> '500mg', '4 mg/5 ml' -> '4mg/5ml', '0.05% w/w' -> '0.05%'
    """
    s = (strength or "").lower().strip()
    if not s:
        return ""
    s = s.replace("w/w", "").replace("w/v", "").replace("v/v", "")
    s = re.sub(r"\d+(?:\.\d+)?", lambda m: _num(m.group(0)), s)
    s = re.sub(r"[a-zµ]+", lambda m: _UNIT_ALIASES.get(m.group(0), m.group(0)), s)
    s = re.sub(r"\s+", "", s)
    return s


def strength_numbers(strength: str) -> list[str]:
    """All numeric values in a strength string, normalized ('500 mg+65 mg' -> ['500', '65'])."""
    return [_num(n) for n in re.findall(r"\d+(?:\.\d+)?", strength or "")]


# ---------------------------------------------------------------------------
# Dosage forms
# ---------------------------------------------------------------------------

# Prescription abbreviations -> dosage-form family.
FORM_PREFIXES: dict[str, str] = {
    "tab": "tablet", "tabs": "tablet", "tablet": "tablet", "tablets": "tablet",
    "cap": "capsule", "caps": "capsule", "capsule": "capsule", "capsules": "capsule",
    "syp": "oral_liquid", "syr": "oral_liquid", "syrup": "oral_liquid",
    "susp": "oral_liquid", "suspension": "oral_liquid", "sol": "oral_liquid",
    "inj": "injection", "injection": "injection", "infusion": "injection", "iv": "injection",
    "supp": "suppository", "suppository": "suppository",
    "drop": "drops", "drops": "drops", "gtt": "drops", "e/d": "drops",
    "crm": "cream", "cream": "cream",
    "oint": "ointment", "ointment": "ointment",
    "gel": "gel", "lotion": "lotion",
    "inh": "inhaler", "inhaler": "inhaler", "rotacap": "inhaler",
    "neb": "nebuliser", "nebuliser": "nebuliser", "nebulizer": "nebuliser",
    "spray": "spray", "sachet": "powder", "powder": "powder",
}

_LOCAL_FORM_WORDS = (
    "cream", "ointment", "gel", "lotion", "hand rub", "shampoo", "mouthwash", "ophthalmic",
    "eye", "ear drop", "nasal", "vaginal", "scalp", "topical", "surgical scrub", "soap",
    "medicated bar", "nail lacquer", "muscle rub", "dental", "rectal ointment", "oral paste",
    "oral gel", "irrigation", "intravitreal", "intracameral", "ocular", "dialysis",
)


def form_family(dosage_form: str) -> str:
    """Map a dataset dosage form (e.g. 'Capsule (Delayed Release)') to a family key."""
    f = (dosage_form or "").lower()
    if not f:
        return ""
    if "inhal" in f or "inhaler" in f or "respirator" in f:
        return "inhaler"
    if "nebuli" in f:
        return "nebuliser"
    if "injection" in f or "infusion" in f:
        return "injection"
    if "suppositor" in f or "pessary" in f:
        return "suppository"
    if "tablet" in f:
        return "tablet"
    if "capsule" in f:
        return "capsule"
    if "drop" in f or "ophthalmic solution" in f or "ophthalmic suspension" in f:
        return "drops"
    if any(k in f for k in ("syrup", "oral solution", "oral suspension", "powder for suspension",
                             "liquid", "oral emulsion", "elixir")):
        return "oral_liquid"
    if "cream" in f:
        return "cream"
    if "ointment" in f:
        return "ointment"
    if "gel" in f:
        return "gel"
    if "lotion" in f:
        return "lotion"
    if "spray" in f:
        return "spray"
    if "powder" in f or "granule" in f or "sachet" in f:
        return "powder"
    return f


def route_for_form(dosage_form: str, generic: str = "") -> str:
    """'local' for topical / eye / ear / nasal preparations, otherwise 'systemic'."""
    if generic_route_hint(generic) == "local":
        return "local"
    f = (dosage_form or "").lower()
    if any(word in f for word in _LOCAL_FORM_WORDS):
        return "local"
    return "systemic"


# ---------------------------------------------------------------------------
# Prices (package container column)
# ---------------------------------------------------------------------------

# A taka amount: "1,250.00" (thousands separator only when decimals follow) or "35.00".
_TAKA = r"৳\s*(\d{1,3}(?:,\d{3})+\.\d+|\d+(?:\.\d+)?)"
_UNIT_PRICE = re.compile(rf"unit\s*price\s*:\s*{_TAKA}", re.IGNORECASE)
_PACK = re.compile(rf"\(?\s*(\d+)\s*'s\s*(pack|strip|box|can|tin)\s*:\s*{_TAKA}\s*\)?", re.IGNORECASE)
_CONTAINER = re.compile(
    rf"(\d+(?:\.\d+)?)\s*(ml|gm|g|mg|mcg|µg|iu|tablets|tablet|capsules|capsule|metered\s+doses|"
    rf"metered\s+sprays|metered\s+spray|doses|puffs)?\s*"
    rf"([a-z][a-z\- ]*?)?\s*(?:\([a-z ]*\))?\s*:\s*{_TAKA}",
    re.IGNORECASE,
)

PER_CONTAINER = {"vial", "ampoule", "pre-filled syringe", "sachet", "cartridge", "pen",
                 "kit", "pack", "tablet pack", "tablet kit", "bag", "suppository", "strip"}


def _money(text: str) -> float:
    return float(text.replace(",", ""))


def parse_package_prices(container_text: str) -> dict[str, Any]:
    """Parse the `package container` column into structured prices.

    Returns a dict with:
      package_options: list of {label, price, quantity, basis, unit_price}
      unit_price / unit_basis: lowest normalized price and what it is "per"
      package_price / package_label: the first listed package
      price_available: bool
    Prices are never invented: if nothing parses, everything is None.
    """
    text = clean_spaces(str(container_text or ""))
    result: dict[str, Any] = {
        "package_options": [],
        "unit_price": None,
        "unit_basis": None,
        "package_price": None,
        "package_label": None,
        "price_available": False,
    }
    if not text or "unavailable" in text.lower():
        return result

    options: list[dict[str, Any]] = []
    unit_prices = [_money(m.group(1)) for m in _UNIT_PRICE.finditer(text)]
    for m in _PACK.finditer(text):
        qty = int(m.group(1))
        price = _money(m.group(3))
        options.append({
            "label": f"{qty}'s {m.group(2).lower()}",
            "price": price,
            "quantity": qty,
            "basis": "per unit",
            "unit_price": round(price / qty, 4) if qty else None,
        })

    stripped = _UNIT_PRICE.sub(" ", _PACK.sub(" ", text))
    for m in _CONTAINER.finditer(stripped):
        amount = float(m.group(1))
        amount_unit = clean_spaces((m.group(2) or "").lower())
        container = clean_spaces((m.group(3) or "").lower())
        price = _money(m.group(4))
        label = clean_spaces(f"{m.group(1)} {amount_unit} {container}")

        def per_amount() -> float | None:
            return round(price / amount, 4) if amount else None

        if amount_unit.startswith("tablet") or amount_unit.startswith("capsule"):
            basis, unit_price = "per unit", per_amount()
        elif "dose" in amount_unit or "spray" in amount_unit or "puff" in amount_unit:
            basis, unit_price = "per dose", per_amount()
        elif container in PER_CONTAINER or amount_unit in ("mg", "mcg", "µg", "iu") or not amount_unit:
            basis, unit_price = f"per {container or 'package'}", price
        elif amount_unit == "ml":
            basis, unit_price = "per ml", per_amount()
        elif amount_unit in ("gm", "g"):
            basis, unit_price = "per g", per_amount()
        else:
            basis, unit_price = f"per {container or 'package'}", price
        options.append({"label": label, "price": price, "quantity": amount,
                        "basis": basis, "unit_price": unit_price})

    # "(10's pack)" next to "5 ml ampoule" means 10 ampoules: give packs the container basis.
    container_bases = [o["basis"] for o in options
                       if o["basis"].startswith("per ") and o["basis"] not in ("per unit", "per ml", "per g", "per dose")]
    if container_bases:
        for o in options:
            if o["label"].endswith(("'s pack", "'s strip", "'s box")):
                o["basis"] = container_bases[0]

    if unit_prices:
        result["unit_price"] = min(unit_prices)
        result["unit_basis"] = "per unit"
    elif options:
        # choose the lowest normalized price among options sharing the most common basis
        bases = [o["basis"] for o in options if o["unit_price"] is not None]
        if bases:
            basis = max(set(bases), key=bases.count)
            best = min(o["unit_price"] for o in options if o["basis"] == basis and o["unit_price"] is not None)
            result["unit_price"] = best
            result["unit_basis"] = basis

    if options:
        result["package_price"] = options[0]["price"]
        result["package_label"] = options[0]["label"]
    elif unit_prices:
        result["package_price"] = unit_prices[0]
        result["package_label"] = "single unit"
    result["package_options"] = options
    result["price_available"] = result["unit_price"] is not None
    return result


# ---------------------------------------------------------------------------
# HTML monograph cleaning
# ---------------------------------------------------------------------------

_HIDDEN_BLOCK = re.compile(
    r"<(div|span)[^>]*(?:display:\s*none|min-str-toggle)[^>]*>.*?</\1>",
    re.IGNORECASE | re.DOTALL,
)
_TAG = re.compile(r"<[^>]+>")
_BLOCK_TAG = re.compile(r"</?(?:li|br|p|div|ul|ol|tr|h\d)[^>]*>", re.IGNORECASE)


def clean_html(raw: Any) -> str:
    """Convert monograph HTML into plain text. Hidden 'preview' duplicates are removed."""
    if raw is None:
        return ""
    text = str(raw)
    if not text or text.lower() == "nan":
        return ""
    text = _HIDDEN_BLOCK.sub(" ", text)
    text = _BLOCK_TAG.sub("\n", text)
    text = _TAG.sub(" ", text)
    text = html.unescape(text)
    lines = [clean_spaces(line) for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def find_sentences(text: str, term: str, max_sentences: int = 2) -> list[str]:
    """Return up to N sentences / list items in `text` that mention `term` (whole word)."""
    if not text or not term:
        return []
    pattern = re.compile(rf"\b{re.escape(term)}\w*", re.IGNORECASE)
    pieces = re.split(r"(?<=[.;])\s+|\n", text)
    hits = [clean_spaces(p) for p in pieces if pattern.search(p)]
    return hits[:max_sentences]


def contains_word(text: str, term: str) -> bool:
    if not text or not term:
        return False
    return re.search(rf"\b{re.escape(term)}", text, re.IGNORECASE) is not None


# ---------------------------------------------------------------------------
# Medicine query parsing ("Tab. Seclo 20mg" -> name / strength / form)
# ---------------------------------------------------------------------------

_FORM_TOKEN = re.compile(r"^([a-z/]+)\.?$", re.IGNORECASE)


def parse_medicine_query(text: str) -> dict[str, Any]:
    """Split a medicine query into brand/generic name, strength and dosage-form hint.

    'Tab. Seclo 20mg'  -> {'name': 'Seclo', 'strength': '20mg', 'form_hint': 'tablet'}
    'Ecosprin 75'      -> {'name': 'Ecosprin', 'strength': None, 'strength_number': '75'}
    """
    raw = clean_spaces(text)
    result: dict[str, Any] = {"raw": raw, "name": "", "strength": None,
                              "strength_number": None, "form_hint": None}
    if not raw:
        return result

    work = raw
    m = STRENGTH_PATTERN.search(work)
    if m and m.group(0).strip():
        result["strength"] = clean_spaces(m.group(0)).strip("() ")
        work = work[: m.start()] + " " + work[m.end():]

    tokens = [t for t in re.split(r"\s+", work.replace(",", " ")) if t]
    # leading dosage-form abbreviation(s): "Tab.", "Cap", "Syp."
    while tokens:
        fm = _FORM_TOKEN.match(tokens[0])
        key = fm.group(1).lower() if fm else ""
        if key in FORM_PREFIXES and len(tokens) > 1:
            result["form_hint"] = result["form_hint"] or FORM_PREFIXES[key]
            tokens.pop(0)
        else:
            break
    # trailing dosage-form word: "Napa Syrup"
    if len(tokens) > 1:
        fm = _FORM_TOKEN.match(tokens[-1])
        key = fm.group(1).lower() if fm else ""
        if key in FORM_PREFIXES:
            result["form_hint"] = result["form_hint"] or FORM_PREFIXES[key]
            result["name_with_form"] = " ".join(tokens)
            tokens.pop()
    # bare trailing number: "Ecosprin 75"
    if not result["strength"] and len(tokens) > 1 and re.fullmatch(r"\d+(?:\.\d+)?", tokens[-1]):
        result["strength_number"] = _num(tokens.pop())

    result["name"] = clean_spaces(" ".join(tokens)).strip(" .,-/:")
    return result
