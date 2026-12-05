# RxLens AI — Project Audit Report (Phase 1 & 2)

Audit date: 2026-12-01
Scope: full repository `multimodal-ddi-checker-main` checked against `capstone project proposal (2).pdf`.
Method: every source file read; existing test run; behaviour probed with real queries against `medicine.csv` / `generic.csv`. **No source code was modified.** All probes ran on a scratch copy so `phr_records.json` in your project was not touched.

---

## 1. What the proposal requires (summary)

| # | Requirement (from proposal) | Section |
|---|---|---|
| R1 | Register / login / secure profiles, family profiles | 1.4, 2 General |
| R2 | Longitudinal PHR: prescriptions, reports, allergies, diagnoses, medication history | 1.3, 2 General |
| R3 | Upload JPEG / PNG / PDF prescriptions **and** manual entry/editing | 1.6, 2 General |
| R4 | OCR with preprocessing, handwriting + print, **user review of ambiguous items** | 2 AI |
| R5 | Bangladeshi brand → generic mapping with fuzzy matching | 1.6 stage 3 |
| R6 | Search by brand, generic, strength, dosage form | 2 General |
| R7 | DDI checking with severity (Minor / Moderate / Major) | 2 AI |
| R8 | Duplicate-therapy detection | 1.3, 2 AI |
| R9 | Drug–allergy and drug–condition screening | 1.3 |
| R10 | Vector DB + RAG pipeline grounded in DDI reference data, source references | 1.6 stage 4, 1.7 |
| R11 | Never label an unknown combination "Safe" | 2 AI |
| R12 | Alternatives must match exact ingredient + strength + dosage form, then rank by price | 1.6 stage 5, 2 AI |
| R13 | Downloadable PDF clinical summary with disclaimer | 1.6 stage 6, 2 General |
| R14 | Privacy / access control; disclaimer on UI and reports | 2 General |
| R15 | Web application (FastAPI/Flask backend, React/Gradio frontend) | 1.1, 3 |
| R16 | Relational DB (PostgreSQL/MySQL) for profiles, PHR, catalog | 3 |
| R17 | Pytest test suite | 3 |
| R18 | Curated local datasets (medicine.csv, generic.csv) loaded and normalized | 4 Milestone 1 |

---

## 2. Repository inventory

| File | Size | Purpose | Real state |
|---|---|---|---|
| `rxlens_core.py` | 6 KB | Loads CSVs, fuzzy brand match, generic safety lookup, alternatives | Works for exact brand names; serious matching bugs (see §4) |
| `rxlens_ddi.py` | 11 KB | Text → candidates, brand resolve, consolidation, DDI / allergy / condition checks | **7 hard-coded DDI pairs**; keyword-based condition rules |
| `rxlens_ocr.py` | 4 KB | OpenCV preprocessing + Tesseract OCR; line parser | Parser works on clean text; OCR path **never executed** (no Tesseract, no test) |
| `rxlens_advisor.py` | 8 KB | Price ranking, safety synthesis, text report | Ranking works; safety extension is dead code (see §4) |
| `phr_ui.py` | 9 KB | JSON-file PHR + interactive CLI menu | CLI only; **no entry point** (`run_cli()` is never called) |
| `test_rxlens.py` | 3 KB | One script-style test | Passes as a script; **pytest collects 0 tests** |
| `notebooks/01_data_exploration.ipynb` | 58 KB | Colab data exploration | Exploration only, not part of app |
| `medicine.csv/medicine.csv` | 3.8 MB | 21,714 brand rows (MedEx-style) | Good data. Note: `medicine.csv` is a **folder**, not a file |
| `generic.csv/generic.csv` | 8.5 MB | 1,711 generic monographs (HTML text) | Good data; 410 rows have no interaction text, 141 no contraindication text |
| `README.md` | 25 B | Title only | Empty |
| `.gitignore`, `LICENSE` | — | Standard | OK |

**Missing files:** `requirements.txt`, any web backend, any frontend, database schema, Dockerfile, `.env.example`, PDF generator, RAG code, setup docs.

**Environment found on your machine:** Python 3.14.4, pandas 3.0.3. `rapidfuzz`, `pytesseract`, and the Tesseract binary are **not installed**, so the project cannot run on your machine as-is.

---

## 3. Existing test run (before any change)

Run in an isolated scratch virtual environment (pandas 3.0.3, rapidfuzz 3.14.6):

```
> python test_rxlens.py
ALL TESTS PASSED SUCCESSFULLY!
Parsed Lines Count: 3
Top Ranked Alternatives: [(1, 'Neopara', 50.0), (2, 'Promel', 53.0), (3, 'Cetam', 60.0)]
Condition Warnings: [{'condition': 'kidney', 'generic': 'ibuprofen', ...}]
EXIT=0

> python -m pytest -q test_rxlens.py
no tests ran in 0.57s
```

Observations:
- The test passes only for the happy path it was written for.
- `pytest` finds nothing because the function is `run_all_tests`, not `test_*`.
- The test writes `phr_records.json` into the working directory, overwriting real patient data each run.

---

## 4. Module-by-module findings (with evidence)

Severity key: **CRITICAL** = can give a clinically wrong / unsafe answer; **HIGH** = feature broken or missing; **MEDIUM** = wrong in some cases; **LOW** = quality.

### 4.1 User authentication and profiles (R1, R14)
- **Not implemented.** No users, passwords, sessions, roles, or family profiles.
- PHR is one global file `phr_records.json`, plaintext, in the current directory. Anyone running the program sees and overwrites the same patient. No data isolation.

### 4.2 Personal Health Record (R2)
File: `phr_ui.py` → `PHRManager`.
- Works: set name/age/allergies/conditions; add medication; remove medication; JSON persistence; corrupt-file fallback.
- Missing: prescription history, medical reports, diagnoses with dates, medication start/stop history, edit of existing medication, multiple patients.
- **HIGH:** `RxLensPHRUI()` default paths are `"medicine.csv"` and `"generic.csv"`, but those are folders in this repo, so the default constructor fails. Only the test passes the correct nested paths.
- **MEDIUM:** `lookup_medicine()` calls `engine.get_generic_info` and `engine.get_alternatives`, which **do not exist** in `RxLensMedicineEngine`. The `callable(getattr(...))` guard hides this, so CLI option 4 always returns `generic_info: None, alternatives: []`.

### 4.3 Prescription OCR (R3, R4)
File: `rxlens_ocr.py`.
- Image path (OpenCV denoise + adaptive threshold + Tesseract) exists but is **unverified**: Tesseract is not installed and no test or UI calls it.
- **No PDF support**; no upload mechanism.
- Tesseract is a printed-text engine; the proposal's handwriting goal (Gemini Vision) is not implemented.
- **No user review / confidence step**, which the proposal explicitly requires.
- Parser defects (probed):
  - `"Tab. Napa 500mg 1+0+1 x 7 days"` → medicine `"Napa x"` (the `x` duration marker leaks).
  - `"Adv: drink water"` → treated as a medicine (filter only knows `advice`, not `adv`).
  - `"Tab. Ace Plus 1 tab tds"` → medicine `"Ace Plus 1 tab"`.
- In `rxlens_ddi.extract_candidates_from_text`, text is split on `+`, so typed combination generics (`Paracetamol + Caffeine`) are broken apart, and `"x 30 days"` becomes a candidate `"x  days"`.

### 4.4 Brand-to-generic mapping (R5, R6)
Files: `rxlens_core.match_brand`, `rxlens_ddi.resolve_medicine`.
- Works: exact brand names (`Napa` → Paracetamol, `Ecosprin` → Aspirin, `Montene` → Montelukast).
- **CRITICAL — fuzzy match ignores strength and picks wrong drugs.** `match_brand` scores the full query (brand + strength) against brand names only:

  | Query | Matched brand | Matched generic |
  |---|---|---|
  | `Seclo 20mg` (omeprazole) | `Eclo` | **Clobetasol ointment** |
  | `Montene 10ml` | `Mon` | Montelukast 10 mg tablet |
  | `Ibuprofen 400mg` | `Profen` | Ibuprofen **100 mg/5 ml suspension** |
  | `Losectil 20mg` | `Losectil` | Omeprazole **40 mg/vial IV injection** |

- **HIGH — strength and dosage form are never used to pick the row.** 7,780 brand names appear on multiple rows (e.g. Seclo: IV 40 mg, capsule 40 mg, capsule 20 mg). Both resolvers take the **first row**, so `Seclo` always resolves to the IV injection.
- **MEDIUM:** misspellings fail in `resolve_medicine` (`Sec1o`, `Ecoprin` → unmatched) even though `match_brand` finds them. The two resolvers disagree; DDI uses the weaker one.
- **MEDIUM:** generic-name fallback is substring-based and arbitrary: `Aspirin` → `Aggreno` (aspirin + dipyridamole combination).
- Confidence score exists in `match_brand` but is not shown or used for user review.
- `get_generic_safety_info` falls back to substring search: input `"ol"` returns `Aclidinium Bromide + Formoterol`. Combination generics (`paracetamol + caffeine`) are not split, so safety info returns `None` for them.

### 4.5 Drug–drug interaction (R7, R8, R11)
File: `rxlens_ddi.check_interactions`.
- Works for the 7 hard-coded pairs, including via brands (`Ecosprin` + `Warfarin` → High alert; `Seclo` + `Clopid` → Moderate alert).
- **HIGH — knowledge base is 7 pairs written in code.** No source, no evidence reference. Everything else returns "no alerts".
- **CRITICAL — unknown medicines are not flagged.** `check_interactions(["xyzzy", "Napa"])` returns `has_risk: False` and no "insufficient evidence" notice. This violates R11.
- **CRITICAL — duplicate therapy silently hidden.** `["Napa", "Ace", "Napa Extra"]`: `Ace` (paracetamol) is **dropped** by de-duplication, no warning; `Napa Extra` (paracetamol + caffeine) not recognised as overlapping. Double paracetamol dosing is a real overdose risk.
- **MEDIUM — false positives from substring matching.** Metformin (`Comet`) + antiseptic `Aquisol` (chlorhexidine + isopropyl **alcohol**) triggers the metformin–alcohol "lactic acidosis" alert.
- Severity labels (`High`, `Moderate-High`, `Moderate`) do not follow the proposal's Minor/Moderate/Major scale.
- `generic.csv` already contains 1,301 MedEx interaction descriptions that the code never uses for DDI.

### 4.6 Allergy and condition warnings (R9)
- **CRITICAL — allergy check is plain substring.** Allergy `penicillin` + `Moxacil` (amoxicillin, a penicillin) → **no alert**. No drug-class mapping.
- Condition rules: only `kidney/renal/ckd` and `liver/hepatic`, each with a short hard-coded drug list. All other conditions (pregnancy, asthma, diabetes, heart failure…) are ignored silently.
- `generic.csv` contraindication text (1,570 rows) is unused by `rxlens_ddi`.
- **HIGH — `RxLensAdvisor.evaluate_patient_safety` extra checks are dead code.** It reads `self.phr.allergies` / `self.phr.conditions`, which do not exist (data lives in `self.phr.data["patient"]`). So these lists are always empty. Same bug makes the report always print `Patient: Patient`.
- No warning when the profile has no allergies/conditions recorded ("missing information").

### 4.7 RAG pipeline (R10)
- **Not implemented.** No document ingestion, chunking, embeddings, vector DB, retrieval, LLM, or citations. No LangChain, ChromaDB, Gemini, or SentenceTransformers code anywhere.
- Usable corpus already exists: `generic.csv` interaction / contraindication / precaution HTML text with a `monograph link` per generic (a citable source).

### 4.8 Alternatives and price comparison (R12)
Files: `rxlens_core.find_equivalent_alternatives`, `rxlens_advisor.rank_alternatives_by_price`.
- Works when the brand resolves correctly: `Napa 500mg` → Neopara, Promel, Cetam (all paracetamol 500 mg tablets).
- **CRITICAL — inherits the wrong-match bug.** `Seclo 20mg` returns **Clobetasol 0.05% ointments** as "equivalent alternatives" for omeprazole.
- **HIGH — compares pack price, not unit price.** Price is read from `Package Size` (e.g. `(510's pack: ৳ 612.00)` for Napa vs `(100's pack: ৳ 50.00)` for Neopara). Different pack sizes make the ranking meaningless. `package container` has the real `Unit Price`.
- **HIGH — 7,779 rows (36%) have no price** because `Package Size` is empty, even though `package container` has one (e.g. `60 ml bottle: ৳ 35.00`). All liquids, injections, and drops lose prices.
- **LOW:** fallback in `rank_alternatives_by_price` reads the first number of `package_size`, which would turn `"100's pack"` into price 100.
- Herbal products (351 rows) are not separated from allopathic.
- No price date / source shown.

### 4.9 PDF report (R13)
- **Not implemented.** `build_report_text` returns plain text with raw Python dicts printed. No PDF library, no disclaimer, no references.

### 4.10 Web app, database, security, deployment (R14–R16)
- No backend API, no frontend, no relational database. Only a terminal menu that is never started.
- No disclaimer text anywhere in the code.
- No `requirements.txt`, no Docker, no setup docs.
- PHI stored unencrypted in a fixed JSON path; tests overwrite it.

### 4.11 Tests (R17)
- One test function, not discoverable by pytest, writes to the real PHR file, and covers none of the defects above.

---

## 5. Preliminary compliance (full matrix comes in Phase 3)

Two scores are given: a strict one (only fully verified requirements count) and a lenient one (partial or defective counts as half).

| Status | Requirements | Count |
|---|---|---|
| 1. Fully implemented & verified | R18 (datasets loaded) | 1 |
| 2. Implemented but defective | R5, R7, R9, R11, R12, R17 | 6 |
| 3. Partially implemented | R2, R3, R6, R8 (dedup exists, but hides duplicates) | 4 |
| 4. Not implemented | R1, R10, R13, R14, R15, R16 | 6 |
| 5. Cannot be verified | R4 (OCR – Tesseract absent, no test image) | 1 |

- **Strict compliance (fully verified): 1 / 18 = 5.6 %.**
- Lenient estimate (partial/defective counted as half): (1 + 10 × 0.5) / 18 = **33 %**.

---

## 6. Prioritized development plan (proposed — awaiting approval)

### P0 — Patient-safety fixes in existing modules (small, keep architecture)
1. `rxlens_core` / `rxlens_ddi`: single shared resolver. Parse strength + dosage form out of the query; pick the row matching brand **and** strength **and** form; return confidence; mark low-confidence results `needs_review`.
2. Alternatives: refuse to return results unless the target matched with high confidence; always filter on generic + strength + form.
3. Price: parse `Unit Price` / bottle price from `package container`; rank by unit price; show "price unavailable" rather than guessing.
4. Duplicate therapy: split combination generics into ingredients; warn when an ingredient appears twice instead of silently dropping.
5. Unknown medicine / no evidence → explicit "Insufficient evidence — not confirmed safe" status. `has_risk` replaced by a three-state result.
6. Allergy: drug-class mapping (e.g. penicillin → amoxicillin, ampicillin, cloxacillin…) using `drug class` from `generic.csv`.
7. Fix `RxLensAdvisor` PHR attribute bug, `lookup_medicine` missing methods, OCR parser noise, word-boundary matching for DDI rules.
8. Convert tests to real pytest tests with a temporary PHR file; add regression tests for every bug above.

### P1 — Proposal features
9. **Backend:** FastAPI app wrapping the existing engines (they stay as the service layer).
10. **Database:** PostgreSQL via SQLAlchemy (SQLite for local dev/tests); users, patients (family), allergies, conditions, prescriptions, medications, reports. Migrate `PHRManager` to it.
11. **Auth:** password hashing (bcrypt/argon2), JWT sessions, per-user data isolation.
12. **OCR:** upload JPEG/PNG/PDF; PDF → images; Tesseract as offline engine plus optional Gemini Vision for handwriting; review-and-confirm screen.
13. **RAG:** ingest `generic.csv` interaction / contraindication text (HTML cleaned, chunked per generic + section) into ChromaDB with SentenceTransformers embeddings; retrieve per drug pair; LLM explanation constrained to retrieved text, with MedEx monograph links as citations; if nothing retrieved → "insufficient evidence". Must work without an API key (retrieval-only mode).
14. **PDF report:** ReportLab, includes patient, meds, DDI with severity, allergy/condition warnings, alternatives, references, disclaimer.
15. **Frontend:** web UI for the full 14-step workflow.

### P2 — Delivery
16. `requirements.txt`, `.env.example`, setup guide for Windows, Docker (backend, frontend, PostgreSQL, Chroma volume, uploads volume), docs, test report.

---

## 7. Decisions needed from you before coding

1. **Frontend:** React (matches "JavaScript/TypeScript frontend" in proposal, more work) or Gradio/Streamlit (Python only, faster, also allowed by proposal)?
2. **LLM / Vision provider:** Google Gemini (named in proposal, needs your API key) — confirm, or use a different one?
3. **Python version:** your machine has 3.14. ChromaDB / SentenceTransformers / PyTorch may lack 3.14 wheels. Recommended: install Python 3.12 for this project (Docker image will use 3.12 either way).
4. **DDI data source:** `generic.csv` interaction text (MedEx, already in repo) as the RAG corpus, plus the existing 7 rules kept as a structured layer. Adding an external DDI dataset requires you to confirm its licence allows use.

---

## 8. Status after repair (added 2026-12-01)

The sections above describe the repository **as originally received** and are kept unchanged as the baseline.

| Audit finding | Status now | Where |
|---|---|---|
| 4.1 No authentication / data isolation | Fixed — bcrypt + JWT, owner checks on every patient route | `backend/app/api` |
| 4.2 PHR limited, broken defaults, lookup broken | Fixed — relational PHR; BUG-08/09 | `backend/app/models`, `phr_ui.py` |
| 4.3 OCR unverified, no PDF, no review, parser noise | Fixed for printed text (real Tesseract tests); PDF supported; mandatory review; BUG-11/12. Handwriting via Gemini not tested live | `rxlens_ocr.py`, `ocr_service.py` |
| 4.4 Wrong fuzzy matches, first-row variant | Fixed — BUG-01/02 | `rxlens_core.py` |
| 4.5 DDI: 7 rules, unknown = safe, duplicates hidden, false positives | Fixed except coverage: still 7 graded rules + ungraded monograph mentions | `rxlens_ddi.py` |
| 4.6 Allergy substring, dead advisor code | Fixed — BUG-04/07 | `rxlens_knowledge.py`, `rxlens_advisor.py` |
| 4.7 No RAG | Implemented — ChromaDB, 5,592 chunks, citations | `rag_service.py` |
| 4.8 Pack prices, missing prices, wrong alternatives | Fixed — BUG-06 (99.5 % priced) | `rxlens_text.py`, `rxlens_core.py` |
| 4.9 No PDF | Implemented | `report_service.py` |
| 4.10 No web app / DB / Docker | Implemented; Docker not yet built (no Docker on dev machine) | `backend/`, `frontend/`, `docker-compose.yml` |
| 4.11 Tests not collected | Fixed — 73 Python + 11 frontend tests | `tests/`, `backend/tests/`, `frontend/src/__tests__/` |

Updated compliance: **15 / 18 verified (83.3 % strict, 91.7 % lenient)** — details in `PROPOSAL_COMPLIANCE_MATRIX.md`.
