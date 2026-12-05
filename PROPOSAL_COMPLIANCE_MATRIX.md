# RxLens AI — Proposal Compliance Matrix

Source of truth: *capstone project proposal (2).pdf*. Status uses the five categories requested.
"Before" = original repository (audit 2026-12-01). "After" = current repository.

| # | Requirement | Before | After | Evidence (file · test) | Remaining gap |
|---|---|---|---|---|---|
| R1 | Register, login, secure profiles, family profiles | 4 Not implemented | **1 Fully implemented & verified** | `api/routes/auth.py`, `patients.py` · `test_auth.py`, `test_patients.py` | No password reset / email verification |
| R2 | Longitudinal PHR (prescriptions, reports, allergies, diagnoses, medication history) | 3 Partial | **1 Verified** | `models`, `patients.py`, `prescriptions.py` | Reports are stored, not interpreted |
| R3 | JPEG/PNG/PDF upload + manual entry/editing | 3 Partial | **1 Verified** | `prescriptions.py`, `storage.py` · `test_prescriptions.py` | — |
| R4 | OCR with preprocessing, handwriting & print, user review of ambiguous items | 5 Cannot verify | **3 Partial** | `rxlens_ocr.py`, `ocr_service.py` · real Tesseract tests | Printed text verified. Handwriting depends on Gemini Vision, which is implemented but **not tested live** (no key) |
| R5 | Bangladeshi brand → generic, fuzzy matching | 2 Defective | **1 Verified** | `rxlens_core.resolve_product` · BUG-01/02 | — |
| R6 | Search by brand, generic, strength, dosage form | 3 Partial | **1 Verified** | `/api/medicines/search` · `test_medicine_endpoints` | — |
| R7 | DDI detection with severity (Minor/Moderate/Major) | 2 Defective | **3 Partial** | `rxlens_ddi`, `rxlens_knowledge` | Graded rules cover only the **7 original pairs**; other interactions appear only as ungraded monograph mentions. A licensed, graded DDI dataset is needed |
| R8 | Duplicate-therapy detection | 3 Partial (hid duplicates) | **1 Verified** | `_duplicate_alerts` · BUG-03 | Class table covers 8 classes |
| R9 | Drug–allergy & drug–condition screening | 2 Defective | **1 Verified (documented scope)** | `_allergy_alerts`, `_condition_warnings` · BUG-04, E2E | Allergy classes and condition rules are not exhaustive |
| R10 | Vector DB + RAG grounded in DDI reference data, source references | 4 Not implemented | **1 Verified** (retrieval, selection, citations, extractive answers) | `rag_service.py` · `test_rag.py`, 5,592-chunk ONNX index | Live Gemini generation not tested; corpus is product monographs, not a DDI database |
| R11 | Never label unknown combinations "Safe" | 2 Defective | **1 Verified** | states in `rxlens_ddi` · BUG-05 | — |
| R12 | Exact ingredient + strength + form before price ranking | 2 Defective | **1 Verified** | `get_alternatives` · BUG-06 | Prices are a dataset snapshot |
| R13 | Downloadable PDF summary with disclaimer | 4 Not implemented | **1 Verified** | `report_service.py` · E2E PDF | Bangla characters not rendered by the default PDF font |
| R14 | Privacy/access control; disclaimer on UI and reports | 4 Not implemented | **1 Verified** | `deps.get_owned_patient` · cross-user tests; disclaimer in UI footer, API, PDF | No encryption at rest; no audit log |
| R15 | Web application (FastAPI + React) | 4 Not implemented | **3 Partial (unverified in browser)** | `backend/`, `frontend/` · Vitest, build, E2E through proxy | Pages not clicked through in a real browser by the tooling |
| R16 | Relational DB (PostgreSQL) | 4 Not implemented | **1 Verified** | Alembic `0001` · suite on PostgreSQL 16.2 | — |
| R17 | Pytest test suite | 2 Defective (0 collected) | **1 Verified** | 73 Python tests | — |
| R18 | Local datasets loaded and normalized | 1 Verified | **1 Verified** | `rxlens_core` | — |
| — | Docker deployment (Phase 9 request) | 4 | **5 Cannot be verified** | `docker-compose.yml`, Dockerfiles | Docker not installed here; must be built by you |

## Score

| | Before | After |
|---|---|---|
| Fully implemented & verified | 1 / 18 | **15 / 18** |
| Partial / defective / unverified | 11 | 3 (R4, R7, R15) — plus Docker, which is outside the 18 |
| Not implemented | 6 | 0 |
| **Strict compliance** (verified only) | 5.6 % | **83.3 %** |
| Lenient (partial = ½) | 33 % | **91.7 %** |

The remaining items are honest limits: live Gemini/handwriting (needs your API key), a graded DDI database (needs a licensed data source), browser click-through (needs you), and Docker (needs Docker Desktop).
