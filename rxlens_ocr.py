"""Prescription OCR and prescription-text parsing for RxLens AI.

Two layers:
1. Text extraction  - images (JPEG/PNG) via OpenCV preprocessing + Tesseract,
                       PDFs via their text layer or by rendering pages (pypdfium2).
                       Every OCR line carries a confidence value.
2. Line parsing      - turns text lines into medicine items
                       (name, strength, dosage form, dose, frequency, duration)
                       and separates instructions ("Adv: drink water") and
                       uncertain lines that a person must review.

Gemini Vision (optional, needs an API key) lives in the backend service layer;
this module works fully offline.
"""

from __future__ import annotations

import os
import re
import shutil
from pathlib import Path
from typing import Any, Callable

from rxlens_knowledge import INSTRUCTION_PREFIXES, INSTRUCTION_WORDS
from rxlens_text import FORM_PREFIXES, STRENGTH_PATTERN, clean_spaces, parse_medicine_query

try:
    import cv2
    import numpy as np
    import pytesseract
    HAS_OCR_LIBS = True
except ImportError:  # pragma: no cover - depends on environment
    HAS_OCR_LIBS = False

try:
    import pypdfium2 as pdfium
    HAS_PDF_LIBS = True
except ImportError:  # pragma: no cover
    HAS_PDF_LIBS = False

# ---------------------------------------------------------------------------
# Patterns (kept public: the original module exported these names)
# ---------------------------------------------------------------------------

NOISE_PREFIXES = re.compile(
    r"^\s*(?:rx|tab\.?|tablet|cap\.?|capsule|inj\.?|injection|syp\.?|syrup|susp\.?|suspension|drop|drops|"
    r"crm\.?|cream|oint\.?|ointment|gel|inh\.?|inhaler|cap|tab)\b[:.\-\s]*",
    re.IGNORECASE,
)

DOSAGE_PATTERN = STRENGTH_PATTERN

SCHEDULE_PATTERN = re.compile(
    r"(?<![\d.])\d+(?:\.\d+)?\s*[+\-]\s*\d+(?:\.\d+)?\s*[+\-]\s*\d+(?:\.\d+)?(?:\s*[+\-]\s*\d+(?:\.\d+)?)?(?![\d.])"
    r"|\b(?:once|twice|thrice|three times|four times)\s+(?:a\s+)?(?:daily|day|weekly)\b"
    r"|\b(?:od|bd|bid|tds|tid|qid|qds|hs|sos|prn|stat|daily|weekly|nocte|mane)\b",
    re.IGNORECASE,
)

DURATION_PATTERN = re.compile(
    r"(?:\b(?:for|x)\s*|[×x]\s*)?\b\d+\s*(?:days?|d|weeks?|wks?|w|months?|mos?|m)\b(?:\s*\(?\s*(?:continue|cont)\.?\)?)?"
    r"|\b(?:continue|cont\.?|to continue|long term|ongoing)\b"
    r"|চলবে|চলিবে|চালিয়ে\s*যাবেন",          # Bangla "continue"
    re.IGNORECASE,
)

DOSE_PATTERN = re.compile(
    r"(?:\b\d+(?:\.\d+)?|½|¼|half|one|two)\s*"
    r"(?:tabs?|tablets?|caps?|capsules?|tsf|tsp|teaspoons?|spoons?|puffs?|drops?|sachets?|amp(?:oule)?s?|vials?)\b\.?",
    re.IGNORECASE,
)

TIMING_PATTERN = re.compile(
    r"\b(?:after|before|with)\s+(?:meals?|food|eat|eating|breakfast|lunch|dinner)\b"
    r"|\b(?:empty stomach|at night|bedtime)\b"
    r"|\b(?:a\.?c|p\.?c)\b\.?",
    re.IGNORECASE,
)

_RX_PREFIX = re.compile(r"^\s*(?:rx|℞)\s*[:.\-]?\s*", re.IGNORECASE)
_NUMBERING = re.compile(r"^\s*(?:\d+\s*[.)]|[-*•▪●])\s*")
_BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_BANGLA_WORDS = re.compile(r"[ঀ-৿]+(?:\s+[ঀ-৿]+)*")

# Letterhead words (doctor degrees, hospital names, addresses). A line containing one of
# these and no strength / schedule / dose is treated as a header, not a medicine.
_LETTERHEAD = re.compile(
    r"\b(?:hospital|clinic|college|university|department|dept|fellow|member|consultant|professor|"
    r"prof|specialist|surgeon|physician|mbbs|fcps|frcs|mrcp|frcp|bcs|bmdc|reg\.?\s*no|chamber|"
    r"diagnostic|centre|center|medical|road|house|floor|dhaka|chattogram|chittagong|sylhet|"
    r"rajshahi|khulna|barishal|rangpur|mymensingh|bangladesh|phone|mobile|cell|email|visiting|"
    r"hours|appointment|serial|ortho|orthopaedic|orthopedic|trauma|casualty|aaos|sicot|deptt|"
    r"nephrology|cardiology|neurology|medicine\s+specialist|kidney\s+disease|brigadier|rtd|cmh)\b",
    re.IGNORECASE,
)
# Strong header markers: a line with one of these is never a medicine, even if OCR noise
# such as "BD" (in "FCPS (Medicine) BD") looks like a schedule.
_STRONG_HEADER = re.compile(
    r"\b(?:mbbs|fcps|frcs|mrcp|frcp|md|ms|dip|deptt|dept)\b\.?|\bdr\.\s|\b(?:name|age|date|sex)\s*:",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Image / PDF text extraction
# ---------------------------------------------------------------------------

def configure_tesseract() -> str | None:
    """Locate the Tesseract executable (env TESSERACT_CMD, PATH, or the Windows default)."""
    if not HAS_OCR_LIBS:
        return None
    candidates = [
        os.environ.get("TESSERACT_CMD"),
        shutil.which("tesseract"),
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ]
    for cmd in candidates:
        if cmd and Path(cmd).exists():
            pytesseract.pytesseract.tesseract_cmd = cmd
            return cmd
    return None


def ocr_available() -> bool:
    return HAS_OCR_LIBS and configure_tesseract() is not None


def _to_gray(img):
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img


def _deskew(gray):
    """Rotate slightly skewed scans so text lines are horizontal."""
    inverted = cv2.bitwise_not(gray)
    thresh = cv2.threshold(inverted, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
    coords = np.column_stack(np.where(thresh > 0))
    if coords.size == 0:
        return gray
    angle = cv2.minAreaRect(coords)[-1]
    angle = -(90 + angle) if angle < -45 else -angle
    if angle > 45:
        angle -= 90
    if abs(angle) < 0.5 or abs(angle) > 15:
        return gray
    h, w = gray.shape[:2]
    matrix = cv2.getRotationMatrix2D((w // 2, h // 2), angle, 1.0)
    return cv2.warpAffine(gray, matrix, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def preprocess_array(img):
    """Grayscale -> upscale small images -> denoise -> deskew -> adaptive threshold."""
    gray = _to_gray(img)
    h, w = gray.shape[:2]
    if w < 1200:
        scale = 1200 / max(w, 1)
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    gray = cv2.fastNlMeansDenoising(gray, h=10)
    gray = _deskew(gray)
    return cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 15)


def preprocess_image(image_path: str):
    """Preprocess a prescription image file for OCR (original public function)."""
    if not HAS_OCR_LIBS:
        raise RuntimeError("OpenCV / pytesseract is not installed in this environment.")
    img = cv2.imread(str(image_path))
    if img is None:
        raise FileNotFoundError(f"Could not read image at: {image_path}")
    return preprocess_array(img)


def _ocr_lines(image, lang: str) -> list[dict[str, Any]]:
    """Run Tesseract and group words into lines with a mean confidence (0-100)."""
    data = pytesseract.image_to_data(image, lang=lang, config="--psm 6",
                                     output_type=pytesseract.Output.DICT)
    lines: dict[tuple, dict[str, Any]] = {}
    for i, word in enumerate(data["text"]):
        word = (word or "").strip()
        conf = float(data["conf"][i]) if str(data["conf"][i]) not in ("", "-1") else -1.0
        if not word or conf < 0:
            continue
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        entry = lines.setdefault(key, {"words": [], "confs": []})
        entry["words"].append(word)
        entry["confs"].append(conf)
    out = []
    for entry in lines.values():
        out.append({
            "text": " ".join(entry["words"]),
            "confidence": round(sum(entry["confs"]) / len(entry["confs"]), 1),
        })
    return out


def extract_lines_from_array(img, lang: str = "eng") -> list[dict[str, Any]]:
    """OCR an image array; tries the thresholded and the plain grayscale version, keeps the better."""
    if not ocr_available():
        raise RuntimeError("Tesseract OCR is not installed or not found. Set TESSERACT_CMD.")
    processed = preprocess_array(img)
    best = _ocr_lines(processed, lang)
    best_score = sum(l["confidence"] for l in best) / len(best) if best else 0
    if best_score < 70:
        alt = _ocr_lines(_to_gray(img), lang)
        alt_score = sum(l["confidence"] for l in alt) / len(alt) if alt else 0
        if alt_score > best_score:
            best = alt
    return best


def extract_text_from_image(image_path: str, lang: str = "eng") -> str:
    """Extract raw text from a prescription image (original public function)."""
    if not HAS_OCR_LIBS:
        raise RuntimeError("OpenCV / pytesseract is not installed in this environment.")
    img = cv2.imread(str(image_path))
    if img is None:
        raise FileNotFoundError(f"Could not read image at: {image_path}")
    return "\n".join(line["text"] for line in extract_lines_from_array(img, lang))


def decode_image_bytes(data: bytes):
    if not HAS_OCR_LIBS:
        raise RuntimeError("OpenCV is not installed in this environment.")
    arr = np.frombuffer(data, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("The file is not a readable image.")
    return img


def pdf_to_images(data: bytes, max_pages: int = 5, scale: float = 300 / 72):
    """Render PDF pages to OpenCV BGR arrays."""
    if not HAS_PDF_LIBS:
        raise RuntimeError("pypdfium2 is not installed in this environment.")
    pdf = pdfium.PdfDocument(data)
    images = []
    try:
        for index in range(min(len(pdf), max_pages)):
            page = pdf[index]
            pil = page.render(scale=scale).to_pil().convert("RGB")
            images.append(cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR))
    finally:
        pdf.close()
    return images


def pdf_text_layer(data: bytes, max_pages: int = 5) -> str:
    """Text embedded in a digital PDF (empty for scanned PDFs)."""
    if not HAS_PDF_LIBS:
        return ""
    pdf = pdfium.PdfDocument(data)
    try:
        parts = []
        for index in range(min(len(pdf), max_pages)):
            textpage = pdf[index].get_textpage()
            parts.append(textpage.get_text_range())
        return "\n".join(parts).strip()
    finally:
        pdf.close()


def extract_from_bytes(data: bytes, mime_type: str, lang: str = "eng") -> dict[str, Any]:
    """Extract text lines from JPEG / PNG / PDF bytes.

    Returns {"engine", "lines": [{"text", "confidence"}], "text"}.
    Digital PDFs use their text layer (confidence 100); scanned ones are OCR'd.
    """
    if mime_type == "application/pdf":
        layer = pdf_text_layer(data)
        if len(layer) > 20:
            lines = [{"text": clean_spaces(l), "confidence": 100.0} for l in layer.splitlines() if l.strip()]
            return {"engine": "pdf-text-layer", "lines": lines, "text": "\n".join(l["text"] for l in lines)}
        lines = []
        for page in pdf_to_images(data):
            lines.extend(extract_lines_from_array(page, lang))
        return {"engine": "tesseract", "lines": lines, "text": "\n".join(l["text"] for l in lines)}
    img = decode_image_bytes(data)
    lines = extract_lines_from_array(img, lang)
    return {"engine": "tesseract", "lines": lines, "text": "\n".join(l["text"] for l in lines)}


# ---------------------------------------------------------------------------
# Prescription line parsing
# ---------------------------------------------------------------------------

Resolver = Callable[[str], dict]


def _strip(pattern: re.Pattern, text: str) -> tuple[str | None, str]:
    m = pattern.search(text)
    if not m or not m.group(0).strip():
        return None, text
    return clean_spaces(m.group(0)), text[: m.start()] + " " + text[m.end():]


def _starts_with_form(text: str) -> bool:
    first = re.split(r"[\s.:]+", text.strip(), maxsplit=1)[0].lower()
    return first in FORM_PREFIXES


def _is_header(text: str) -> bool:
    """'Patient: ...', 'Adv: ...', 'Follow up ...' style lines."""
    low = text.lower().strip()
    return any(re.match(rf"^{re.escape(prefix)}\b\s*[:.\-]?", low) for prefix in INSTRUCTION_PREFIXES)


def _has_medicine_signal(text: str) -> bool:
    """Strength, schedule (1+0+1, bd) or dose (1 tab) present on the line."""
    return bool(STRENGTH_PATTERN.search(text) or SCHEDULE_PATTERN.search(text) or DOSE_PATTERN.search(text))


def _is_instruction(text: str) -> bool:
    if _is_header(text):
        return True
    if _STRONG_HEADER.search(text) and not STRENGTH_PATTERN.search(text):
        return True
    low = text.lower()
    if _has_medicine_signal(text):
        return False
    return any(word in low for word in INSTRUCTION_WORDS) or bool(_LETTERHEAD.search(text))


def parse_line(raw_line: str, resolver: Resolver | None = None,
               ocr_confidence: float | None = None) -> dict[str, Any]:
    """Parse one prescription line.

    kind: 'medicine'   - confidently a medicine
          'candidate'  - probably a medicine, needs review
          'uncertain'  - unclear text, kept for review
          'ignored'    - header / instruction / empty
    """
    line = clean_spaces(raw_line)
    item: dict[str, Any] = {
        "raw_line": line, "kind": "ignored", "medicine_query": "", "strength": None,
        "dosage_form": None, "dose": None, "frequency": None, "schedule": None,
        "duration": None, "instructions": None, "confidence": 0.0,
        "ocr_confidence": ocr_confidence, "needs_review": True, "reasons": [],
    }
    work = _NUMBERING.sub("", line.translate(_BANGLA_DIGITS))   # ১+০+১ -> 1+0+1
    work = _RX_PREFIX.sub("", work)
    if len(work) < 2:
        return item

    has_form = _starts_with_form(work)
    if not has_form and _is_instruction(work):
        item["reasons"].append("Looks like an instruction or header, not a medicine.")
        return item

    duration, work = _strip(DURATION_PATTERN, work)
    frequency, work = _strip(SCHEDULE_PATTERN, work)
    timing, work = _strip(TIMING_PATTERN, work)
    dose, work = _strip(DOSE_PATTERN, work)
    # Bangla words (e.g. "প্রতিদিন" = daily, "খাবার পরে" = after food) are instructions,
    # never part of a medicine name.
    bangla = [clean_spaces(m) for m in _BANGLA_WORDS.findall(work)]
    if bangla:
        work = _BANGLA_WORDS.sub(" ", work)
        timing = " ".join(p for p in [timing, *bangla] if p)
    work = re.sub(r"(?<!\w)[×x](?!\w)", " ", work)            # stray "x" from "x 7 days"
    work = re.sub(r"[()\[\]{}|/]", " ", work)

    parsed = parse_medicine_query(work)
    name = parsed["name"]
    # "500mg/750mg": the first strength was taken; any further strength must not stay in the name.
    extra_strengths = [clean_spaces(m.group(0)) for m in STRENGTH_PATTERN.finditer(name) if m.group(0).strip()]
    if extra_strengths:
        name = STRENGTH_PATTERN.sub(" ", name)
        item["reasons"].append(
            f"More than one strength written ({', '.join([parsed['strength'] or ''] + extra_strengths).strip(', ')}); "
            "choose the one prescribed.")
    name = re.sub(r"(?:\s+\d+(?:\.\d+)?)+$", "", clean_spaces(name)).strip(" .,-/:")   # trailing stray numbers
    item.update({
        "medicine_query": name,
        "strength": parsed["strength"] or parsed.get("strength_number"),
        "dosage_form": parsed["form_hint"],
        "dose": dose,
        "frequency": frequency,
        "schedule": frequency,   # original field name
        "duration": duration,
        "instructions": timing,
    })
    if not name or not re.search(r"[a-zA-Z]{2,}", name):
        item["kind"] = "ignored"
        item["reasons"].append("No medicine name found on this line.")
        return item

    resolved = None
    if resolver is not None:
        try:
            form_word = next((k for k, v in FORM_PREFIXES.items() if v == item["dosage_form"]), None)
            resolved = resolver(" ".join(p for p in (form_word, name, item["strength"]) if p))
        except Exception:  # resolver failures must never break parsing
            resolved = None
    recognised = bool(resolved and resolved.get("matched") and resolved.get("status") in ("exact", "generic"))
    fuzzy = bool(resolved and resolved.get("matched") and resolved.get("status") == "fuzzy")
    item["resolution"] = (
        {k: resolved.get(k) for k in ("status", "matched", "generic", "brand", "confidence", "candidates")}
        if resolved else None
    )

    score = 0.0
    score += 0.35 if has_form else 0.0
    score += 0.15 if item["strength"] else 0.0
    score += 0.1 if frequency or dose else 0.0
    score += 0.6 if recognised else (0.3 if fuzzy else 0.0)
    if resolver is None and has_form:
        score += 0.2
    if ocr_confidence is not None and ocr_confidence < 70:
        score -= 0.2
        item["reasons"].append(f"OCR confidence is low ({ocr_confidence:.0f}%).")
    item["confidence"] = round(max(0.0, min(1.0, score)), 2)

    if has_form or recognised:
        item["kind"] = "medicine"
    elif fuzzy or item["strength"] or frequency or dose:
        item["kind"] = "candidate"
        item["reasons"].append("Possible medicine; please confirm the name.")
    else:
        item["kind"] = "uncertain"
        item["reasons"].append("Unclear text; kept for manual review.")

    if resolver is not None and not recognised:
        item["reasons"].append("Name not found exactly in the medicine dataset.")
    # Plausibility: "4+0+1" is usually an OCR misread of "1+0+1" (4 and 1 look alike).
    implausible = bool(extra_strengths)   # two strengths written: the user must pick one
    if frequency and re.search(r"\d", frequency):
        doses = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", frequency)]
        if any(d > 2 for d in doses):
            implausible = True
            item["reasons"].append(
                f"Unusual frequency '{frequency}' (more than 2 units at one time); check against the original.")
    if resolved and resolved.get("needs_review"):
        item["reasons"].extend(r for r in resolved.get("reasons", []) if r not in item["reasons"])
    item["needs_review"] = bool(
        item["kind"] != "medicine"
        or implausible
        or (resolver is not None and not recognised)
        or (resolved is not None and resolved.get("needs_review"))
        or item["confidence"] < 0.6
        or (ocr_confidence is not None and ocr_confidence < 70)
    )
    return item


def analyze_prescription_text(raw_text: str, resolver: Resolver | None = None,
                              line_confidences: list[float | None] | None = None) -> dict[str, Any]:
    """Split prescription text into medicine items, uncertain lines and ignored lines."""
    items, uncertain, ignored = [], [], []
    lines = (raw_text or "").splitlines()
    for idx, raw_line in enumerate(lines):
        if not raw_line.strip():
            continue
        conf = line_confidences[idx] if line_confidences and idx < len(line_confidences) else None
        parsed = parse_line(raw_line, resolver=resolver, ocr_confidence=conf)
        parsed["line_index"] = idx
        if parsed["kind"] in ("medicine", "candidate"):
            items.append(parsed)
        elif parsed["kind"] == "uncertain":
            uncertain.append(parsed)
        else:
            ignored.append(parsed)
    return {
        "items": items,
        "uncertain_lines": uncertain,
        "ignored_lines": ignored,
        "requires_review": any(i["needs_review"] for i in items) or bool(uncertain),
    }


def parse_prescription_lines(raw_text: str, resolver: Resolver | None = None) -> list[dict[str, Any]]:
    """Original public function: medicine items found in prescription text."""
    return analyze_prescription_text(raw_text, resolver=resolver)["items"]


def build_ddi_input_text(raw_text: str, resolver: Resolver | None = None) -> str:
    """Convert prescription text into clean 'name strength' lines for DDI checking."""
    lines = []
    for item in parse_prescription_lines(raw_text, resolver=resolver):
        part = item["medicine_query"]
        if item["strength"]:
            part = f"{part} {item['strength']}"
        lines.append(part)
    return "\n".join(lines)
