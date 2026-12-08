# RxLens AI — Implementation Log

Each entry: **feature/bug · previous behaviour · problem · files · new implementation · testing · result.**
Dates: all work done 2026-12-01. Git commits: `af7c6c3` (original checkpoint) → `fcc509d` (P0 fixes) → `7e2d9dd` (backend) → `60c8d1f` (frontend + E2E fixes) → docs/Docker commit.

---

## Phase 0 — Safety checkpoint

| | |
|---|---|
| Previous behaviour | Folder was a ZIP download, not a git repository. No remote. |
| Action | Created `backup-original-2026-12-01.zip` in the parent folder, ran `git init`, committed the untouched original as `af7c6c3`. No remote added, nothing pushed. |
| Environment | Installed Python 3.12.13 with `uv` (user-level, no admin). Project venv: `.venv`. Tesseract 5.4 was already installed at `C:\Program Files\Tesseract-OCR` (not on PATH; the code now finds it automatically). |

---

## P0 — Confirmed safety bugs

### BUG-01 Brand + strength matching
- **Previous:** `match_brand()` scored the whole query (`"Seclo 20mg"`) against brand names with `fuzz.WRatio`, whose partial matching preferred the short brand `Eclo`.
- **Problem:** `Seclo 20mg` (omeprazole) matched **clobetasol ointment**; alternatives for omeprazole were ointments.
- **Files:** `rxlens_text.py` (new: `parse_medicine_query`, `normalize_strength`), `rxlens_core.py` (`resolve_product`).
- **New:** the query is split into name / strength / dosage-form hint first. Order: exact brand → exact generic → fuzzy (`fuzz.ratio`, ≥ 85 % and ≥ 4 points ahead of any *different* drug, never for names < 4 letters). Fuzzy results always carry `needs_review=True`; weaker hits are returned only as suggestions. Every result has a `confidence` and `reasons`.
- **Testing:** `tests/test_bug_regressions.py::test_bug01_*` (3 tests).
- **Result:** pass. `Seclo 20mg` → Seclo 20 mg Capsule (Delayed Release), omeprazole.

### BUG-02 Wrong product variant (first CSV row)
- **Previous:** both resolvers took `matched_rows.iloc[0]`.
- **Problem:** `Seclo` always meant the IV injection (first row); strength/form ignored.
- **Files:** `rxlens_core.py` (`_select_variant`).
- **New:** variants are filtered by normalized strength, then dosage-form family. A product is "resolved" only if exactly one (ingredients, strength, form) variant remains. If strength is given but form is not and exactly one tablet/capsule exists, it is chosen **and flagged** ("assumed Tablet — please confirm"). Otherwise the variant list is returned for the user to choose. A strength that does not exist is reported, not ignored.
- **Testing:** `test_bug02_*` (3 tests).
- **Result:** pass.

### BUG-03 Duplicate paracetamol hidden
- **Previous:** `consolidate_medications()` de-duplicated by generic name, silently dropping `Ace`.
- **Files:** `rxlens_ddi.py` (`consolidate_medications`, `_duplicate_alerts`), `rxlens_text.split_ingredients`.
- **New:** every input is kept (with `entry_id` and `source`). Combination generics are split into base ingredients (salts removed: "Warfarin Sodium" → warfarin). Two alert types: *same active ingredient* (lists every medicine and which are combination products) and *same drug class* (e.g. two NSAIDs).
- **Testing:** `test_bug03_*` (2 tests).
- **Result:** pass — `Napa + Ace + Napa Extra` → "3 entries contain paracetamol".

### BUG-04 Penicillin allergy missed amoxicillin
- **Previous:** substring match of allergy text against brand/generic text.
- **Files:** `rxlens_knowledge.py` (new `ALLERGY_CLASSES`), `rxlens_ddi._allergy_alerts`.
- **New:** a structured table of 8 classes (penicillins, cephalosporins, carbapenems, sulfonamides, NSAIDs, macrolides, quinolones, tetracyclines). Match types: `direct_ingredient`, `drug_class`, `same_class_as_allergen`, `possible_cross_reactivity` (certainty "uncertain", Moderate), `dataset_drug_class`. Each alert names its source. The table is not exhaustive and the docs say so.
- **Why not the dataset's drug class only:** `generic.csv` classes are inconsistent (ibuprofen = "Drugs for Osteoarthritis", ampicillin = blank).
- **Testing:** `test_bug04_*` (3 tests, including no false alert for paracetamol).
- **Result:** pass.

### BUG-05 Unknown medicine treated as safe
- **Previous:** `has_risk: False` for `["xyzzy", "Napa"]`.
- **Files:** `rxlens_ddi.check_interactions`.
- **New:** per-pair and overall states: `KNOWN_INTERACTION`, `MONOGRAPH_MENTION`, `NO_INTERACTION_FOUND_IN_AVAILABLE_EVIDENCE` (labelled "not a confirmation of safety"), `INSUFFICIENT_EVIDENCE`, `UNKNOWN_MEDICINE`; plus `requires_professional_verification: true`, `is_confirmed_safe: false` always, `unknown_medicines`, and `information_gaps` (e.g. "No allergies are recorded").
- **Testing:** `test_bug05_*` (2 tests).
- **Result:** pass.

### BUG-06 Price per pack instead of per unit
- **Previous:** price taken from `Package Size` (pack total). 7,779 rows had no price.
- **Files:** `rxlens_text.parse_package_prices`, `rxlens_core` (price columns, `get_alternatives`).
- **New:** prices parsed from `package container`: unit price, pack price, bottle/tube/vial/ampoule/dose prices; normalized to per unit / per ml / per g / per vial / per dose. Alternatives are ranked only against the same basis; others are listed as "not directly comparable"; missing prices stay "unavailable". Original package price shown separately.
- **Coverage:** priced rows 13,935 → 21,606 of 21,714 (99.5 %). Remaining 108 are "Price Unavailable", "Not for sale" or kits.
- **Testing:** `test_bug06_*` (4 tests).
- **Result:** pass. Napa 500 mg: ৳1.20/unit (pack ৳612 shown separately).

### BUG-07 Advisor used non-existent PHR attributes
- **Previous:** read `self.phr.allergies`, `.conditions`, `.patient_name` → always empty / "Patient".
- **Files:** `rxlens_advisor.py`.
- **New:** reads `phr.data["patient"]`; screening is done once in the DDI engine with real data; report shows patient, allergies, conditions, all alert types and the disclaimer.
- **Testing:** `test_bug07_advisor_uses_real_patient_profile`.
- **Result:** pass.

### BUG-08 CLI lookup called missing methods
- **Previous:** `engine.get_generic_info` / `engine.get_alternatives` did not exist; guarded by `callable(getattr(...))`, so option 4 always returned nothing.
- **Files:** `phr_ui.lookup_medicine`, `rxlens_core` (`get_monograph`, `get_alternatives`).
- **Testing:** `test_bug08_lookup_medicine_returns_real_data`. **Result:** pass.
- Also fixed: CLI menu printed option 6 before 4; added `if __name__ == "__main__"` entry point.

### BUG-09 Dataset paths
- **Previous:** defaults `"medicine.csv"` pointed to a *folder*; worked only from one directory.
- **Files:** `rxlens_core.resolve_dataset_path`, `phr_ui.py` (PHR file now `<project>/data/phr_records.json`).
- **Testing:** `test_bug09_*` (runs the engine from a temp directory; accepts old folder-style paths). **Result:** pass.

### BUG-10 Metformin + isopropyl alcohol false positive
- **Previous:** rule matching used substrings (`"alcohol" in "isopropyl alcohol"`).
- **Files:** `rxlens_ddi._rule_alerts`, `rxlens_text.route_for_form`.
- **New:** rules match exact base ingredients only. When a near-miss is skipped, a `rule_notes` entry explains why ("different substance… an antiseptic, not a drink"). Rules are also not applied to local/topical products, with a note. Typing `alcohol` still triggers the metformin rule.
- **Testing:** `test_bug10_*` (2 tests). **Result:** pass.

### BUG-11 Prescription parsing noise
- **Previous:** `"Napa x"`, `"Adv: drink water"` as a medicine, `"Ace Plus 1 tab"`.
- **Files:** `rxlens_ocr.py` (`parse_line`, `analyze_prescription_text`).
- **New:** extracts duration (`x 7 days`), frequency (`1+0+1`, `bd`, `tds`), dose (`1 tab`), timing (`after meal`) before reading the name. Lines are classified `medicine`, `candidate`, `uncertain` (kept for review) or `ignored` (headers / advice). Each line gets a confidence score and reasons.
- **Testing:** `test_bug11_*` (2 tests). **Result:** pass.

### BUG-12 (found during end-to-end testing) OCR misread frequency
- **Previous:** Tesseract read `1+0+1` as `4+0+1` on a generated JPEG; the line was not flagged.
- **New:** any schedule with > 2 units at one time is flagged for review.
- **Testing:** `test_implausible_frequency_flagged_for_review`. **Result:** pass.

### BUG-13 (found during end-to-end testing) Timestamps 6 hours off
- **Previous:** SQLite drops time zones; UTC times came back naive and were read as Bangladesh time (PDF showed run 14:22 vs generated 20:22).
- **Files:** `backend/app/models/__init__.py` (`UTCDateTime` type).
- **Testing:** `test_timestamps_are_utc_aware`. **Result:** pass.

---

## P1 — New features

| Feature | Files | Testing | Result |
|---|---|---|---|
| FastAPI backend (routers, schemas, services, repositories, logging, error handling, security headers) | `backend/app/**` | `backend/tests/*` | pass |
| PostgreSQL / SQLite via SQLAlchemy 2 + Alembic migration `0001` | `backend/app/models`, `backend/alembic/` | migration up/down test; full API suite on PostgreSQL 16.2 | pass |
| Auth: bcrypt, JWT, logout revocation, login rate limit, timing-safe unknown email | `core/security.py`, `api/routes/auth.py`, `api/deps.py` | `test_auth.py` (10) | pass |
| PHR: self + family profiles, allergies, diagnoses, medications (stop/restart), medical report files, per-user isolation | `api/routes/patients.py` | `test_patients.py` (9) | pass |
| Prescription workflow: upload JPEG/PNG/PDF or text → OCR → items with confidence → review/edit/add → confirm → medications | `api/routes/prescriptions.py`, `services/ocr_service.py`, `rxlens_ocr.py` | `test_prescriptions.py` (11, real Tesseract) | pass |
| Gemini Vision OCR + Gemini grounded generation (optional, env key) with fallbacks | `services/gemini_client.py` | mocked tests only | pass (live API **not** tested — no key) |
| RAG: 5,592 chunks from `generic.csv`, MiniLM embeddings, ChromaDB, filtered retrieval, evidence selection, citation-validated generation | `services/rag_service.py`, `cli.py` | `test_rag.py` (8) | pass |
| Safety check orchestration + history | `services/safety_service.py`, `api/routes/safety.py` | `test_safety_api.py` (8) | pass |
| PDF report (ReportLab) | `services/report_service.py` | E2E + API tests; PDF inspected | pass |
| React frontend (8 pages) | `frontend/src/**` | Vitest (11) + production build | pass |
| Docker (backend, frontend, PostgreSQL, volumes, health checks) | `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml` | YAML/shell validated; Linux wheels resolved | **not built — Docker not installed** |

---

## Phase 2 — Fixes from real prescriptions, live Gemini and Docker (2026-12-05 – 2026-12-07)

Found by uploading two real handwritten prescriptions, running Gemini live and running the Docker stack. Each fix has a regression test (`tests/test_bug_regressions.py`, `backend/tests/*`).

| # | Bug / feature | Previous behaviour | Files | New behaviour | Test | Result |
|---|---|---|---|---|---|---|
| BUG-14 | Prescription counted twice | Active meds copied from a confirmed prescription were analysed again when that prescription was also selected → false duplicate-therapy alerts | `services/safety_service.py` | Active meds from the selected prescription are skipped | `test_confirmed_prescription_not_counted_twice` | pass |
| BUG-15 | Letterhead read as medicines | Hospital name, degrees ("Fellow Member", "MBBS, FCPS (Medicine) BD") became "uncertain medicine" lines; "BD" looked like twice-daily | `rxlens_ocr.py` | Letterhead words and strong header markers (degrees, Dr., Name/Age/Date) are ignored | `test_letterhead_lines_are_ignored`, `test_real_prescription_lines` | pass |
| BUG-16 | Hyphenated brands not matched | "Cardizem SR", "Zif CI" did not match "Cardizem-SR", "Zif-CI" | `rxlens_text.normalize_brand` | Hyphen and space treated the same | `test_hyphenated_brand_matches_spaced_spelling` | pass |
| BUG-17 | Bangla text in prescriptions | "চলবে" not a duration; Gemini's "১+০+১/প্রতিদিন" stuck to the medicine name | `rxlens_ocr.py` | Bangla digits converted; Bangla words kept as instructions; "চলবে" = continue | `test_gemini_bangla_output_parsed` | pass |
| BUG-18 | Fuzzy match ignored strength | "prosen 50mg" matched **Rosen** (a contraceptive, no 50 mg product) instead of Prosan (losartan 50 mg) | `rxlens_core.resolve_product` | Candidates that exist in the written strength are ranked first; still flagged for review | `test_gemini_bangla_output_parsed` | pass |
| BUG-19 | "Save as typed" stored the guess | Confirming an uncertain name saved the fuzzy guess as the medicine | `api/routes/patients.py` | Stored exactly as typed, `unverified` | `test_misspelled_medication_needs_confirmation` | pass |
| BUG-20 | Gemini model retired | `gemini-2.5-flash` returns 404 for new API users → silent Tesseract fallback | `core/config.py`, `.env.example`, `docker-compose.yml` | Default `gemini-3.5-flash` (best of the models tested on the real prescription) | live check | pass |
| BUG-21 | OCR confidence lost on fallback | `tesseract (fallback)` items had no OCR % | `services/ocr_service.py` | Confidence kept for any Tesseract run | existing OCR tests | pass |
| BUG-22 | "after/before eat", double strengths | "Pantonix 40mg Before eat" kept the instruction in the name; "500mg/750mg" left 750mg in the name | `rxlens_ocr.py` | Both separated; two strengths require review | `test_gemini_after_eat_and_double_strength` | pass |
| BUG-23 | Same prescription confirmed twice | Uploading the same prescription again duplicated every active medication | `api/routes/prescriptions.py`, `PrescriptionReviewPage.jsx` | Confirm returns 409 with overlaps; user chooses *Skip* or *Add anyway* | `test_confirm_warns_when_medicine_already_active` | pass |
| BUG-24 | Misleading AI label | An AI refusal ("insufficient evidence") was labelled "AI-generated summary"; RAG question did not state drug class | `services/rag_service.py`, `services/safety_service.py` | Label only on real AI answers; class (e.g. NSAID) stated in the question | full suite | pass |
| BUG-25 | No Gemini timeout | A slow Gemini call could hang an upload forever | `services/gemini_client.py` | 60 s timeout, then fallback | Docker E2E | pass |
| BUG-26 | Upload froze the whole server | Async upload route ran OCR / Gemini on the event loop; health check timed out | `api/routes/prescriptions.py` | OCR runs in a worker thread | Docker E2E | pass |
| FEAT | Instructions on review page | Parsed instructions ("after meal", "প্রতিদিন") were saved but not shown | `PrescriptionReviewPage.jsx`, `schemas` | Editable "Instructions" column | frontend build + tests | pass |
| FEAT | Faster Docker rebuilds | Any code change rebuilt the RAG index (~10 min) | `backend/Dockerfile` | Index built in its own stage from only the files it depends on | Docker rebuild | pass |
| VERIFY | Docker | Not built (Docker missing) | — | Docker Desktop 29.10.1: build, health checks, full workflow, persistence after `down`/`up` | manual E2E | pass |

## Phase 3 — Frontend design and Bangla support (2026-12-08)

| ID | Change | Why | Files | Safety rule kept | Check | Result |
|---|---|---|---|---|---|---|
| UI-01 | New design: sidebar with icons, split-screen login, dashboard hero and "safety journey" tracker | Original UI looked plain for users and the showcase | `frontend/src/App.jsx`, `styles.css`, `pages/DashboardPage.jsx`, `components/Icon.jsx`, `AuthLayout.jsx` | Journey steps are computed from the patient's real records (no sample data) | browser screenshots, frontend tests | pass |
| UI-02 | Illustrated banner per feature page and dashboard card art | Make each feature recognisable | `components/FeatureArt.jsx`, `PageBanner.jsx`, `ScanIllustration.jsx`, all pages | Inline SVG only (no external images); animations off when the OS asks for reduced motion | browser screenshots | pass |
| I18N-01 | English / Bangla switch | General users in Bangladesh should understand the app | `frontend/src/i18n.jsx`, all pages | UI preference only (browser storage), not sent to the server | `i18n.test.jsx` | pass |
| I18N-02 | Bangla safety results | Results must be understandable without inventing clinical text | `frontend/src/safetyText.js`, `components/SafetyResults.jsx`, `SeverityBadge.jsx`, `Disclaimer.jsx` | Only the 7 curated rules are translated (same meaning); other sentences are built from structured fields; unknown text, monograph excerpts and RAG/AI answers stay in English and are labelled; "no interaction found" never becomes "safe" | `i18n.test.jsx` | pass |
| I18N-03 | Easy report (Bangla / English) | A printable report a patient can read | `frontend/src/pages/ReportPage.jsx` | Summary uses only counts from the saved result; generic next steps (show a doctor, do not change medicines alone) | printed to PDF, Bangla text checked | pass |
| VERIFY | GitHub `main` after PRs #14 and #15 | Final check of the merged repository | fresh clone | — | 80 Python tests, 15 frontend tests, production build | pass |

