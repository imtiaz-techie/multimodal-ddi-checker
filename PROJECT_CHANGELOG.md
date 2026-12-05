# Changelog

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
