# Changelog

## [1.0.2] — 2026-12-08

### Added
- English / Bangla language switch (EN | বাংলা) on every page, remembered in the browser.
- Bangla safety results: curated rule text translated faithfully; allergy, duplicate, condition and missing-information messages built from the structured result. The original English stays underneath. Monograph excerpts and RAG answers are shown in the original English and labelled, so no clinical text is invented.
- "Easy report" page (`/safety/:id/report`) in Bangla or English: plain-language summary, "what to do now" steps and full findings; print or save as PDF from the browser (Bangla text shaping handled by the browser).
- 4 frontend tests for the language switch and Bangla text helpers (15 total).

### Changed (frontend design only, no behaviour change)
- Sidebar navigation with icons; mobile menu on small screens.
- Split-screen login and register pages with a feature overview.
- Dashboard hero banner, clickable stat cards and a coloured system-status list.
- New theme: soft shadows, rounded cards, gradient buttons, focus rings, styled tables and severity-coloured findings.
- Animated prescription-scan illustration (login and dashboard), drifting colour blobs and glass feature cards on login.
- Dashboard "safety journey" tracker (profile → upload → confirm → safety check), computed from the patient's real records.
- Illustrated, colour-themed page banner for every feature (profile, medications, prescriptions, review, safety, medicines, history) and matching art on the dashboard cards.
- Safety result banner with status icon; entrance animations (disabled when the OS asks for reduced motion).

## [1.0.1] — 2026-12-07

### Fixed (found with real handwritten prescriptions, live Gemini and Docker)
- Letterhead lines (hospital, degrees, Name/Age/Date) no longer offered as medicines.
- Hyphenated brand names (Cardizem-SR, Zif-CI) match spaced spellings.
- Bangla digits and words in prescriptions (১+০+১, প্রতিদিন, চলবে) handled.
- Written strength now guides fuzzy matching (prosen 50mg → Prosan, not the contraceptive Rosen).
- "after/before eat" instructions and double strengths (500mg/750mg) separated from the name.
- A confirmed prescription is no longer analysed twice; confirming the same medicines again asks first.
- "Save as typed" keeps the typed name unverified instead of the fuzzy guess.
- Default Gemini model `gemini-3.5-flash` (2.5-flash closed to new users); 60 s timeout with fallback.
- Upload OCR no longer blocks the server; AI label shown only for real AI answers.

### Added
- Editable "Instructions" column on the prescription review page.
- Separate Docker build stage for the RAG index (code changes rebuild in seconds).

### Verified
- Docker stack (build, health, full workflow, persistence), live Gemini Vision on handwriting, browser walkthrough. Proposal compliance 17/18.

## [1.0.0] — 2026-12-01

### Fixed (patient safety)
- Brand + strength queries matched the wrong drug (`Seclo 20mg` → clobetasol ointment).
- Product variant chosen from the first CSV row, ignoring strength and dosage form.
- Duplicate medicines were silently dropped; no duplicate-therapy warning.
- Penicillin allergy did not flag amoxicillin.
- Unknown medicines were reported as no risk.
- Prices compared per pack instead of per unit; 36 % of products had no price.
- Advisor ignored the patient's allergies/conditions and printed "Patient: Patient".
- CLI medicine lookup called non-existent methods.
- Dataset default paths pointed to folders.
- Metformin + isopropyl-alcohol antiseptic produced a false interaction alert.
- Prescription parser treated advice lines and noise as medicines.
- Implausible OCR schedules (e.g. `4+0+1`) were not flagged.
- Timestamps were 6 hours off when using SQLite.

### Added
- FastAPI backend with JWT auth, family health profiles, allergies, diagnoses, medications, medical report files, prescriptions, safety-check history.
- Prescription upload (JPEG/PNG/PDF) with OCR, confidence scores and a mandatory review/confirm step.
- Optional Google Gemini integration (vision OCR + grounded explanations) with offline fallbacks.
- RAG pipeline over `generic.csv` monographs (ChromaDB + MiniLM embeddings) with citation checking.
- Structured safety engine with explicit evidence types and safety states.
- Clinically constrained price comparison by unit price.
- PDF clinical summary.
- React web frontend.
- PostgreSQL support and Alembic migrations.
- Docker Compose deployment (PostgreSQL, backend, frontend).
- 73 Python tests and 11 frontend tests; documentation set.

### Kept
- Original modules and public function names (`RxLensMedicineEngine`, `RxLensDDIEngine`, `parse_prescription_lines`, `build_ddi_input_text`, `RxLensAdvisor`, `RxLensPHRUI`), the CLI and the original `test_rxlens.py`, which runs unchanged.

## [0.1.0] — original
- Prototype engine modules, JSON-file PHR and CLI (state audited in `PROJECT_AUDIT_REPORT.md`).
