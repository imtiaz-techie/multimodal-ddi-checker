# RxLens AI — Test Report

Run date: 2026-12-01 · Windows 11 · Python 3.12.13 · Node 24.15 · Tesseract 5.4.0
All numbers below are from real runs. Nothing is estimated.

## 1. Summary

| Suite | Command | Result |
|---|---|---|
| Engine + regression tests (`tests/`) | `.venv\Scripts\python -m pytest tests` | **32 passed** |
| API / integration tests (`backend/tests/`) on SQLite | `.venv\Scripts\python -m pytest backend/tests` | **48 passed** |
| Whole Python suite | `.venv\Scripts\python -m pytest` | **80 passed, 0 skipped, 0 failed** (≈37 s) |
| API tests on **PostgreSQL 16.2** (portable server, temporary) | `RXLENS_TEST_DATABASE_URL=… pytest backend/tests` | **45 passed** (run before the 46th test was added) |
| Frontend (Vitest + Testing Library) | `cd frontend; npm test` | **11 passed** |
| Frontend production build | `npm run build` | success (227 kB JS, 70 kB gzipped) |
| `npm audit` | | **0 vulnerabilities** |
| Original `test_rxlens.py` (unchanged file) | `python test_rxlens.py` and via `tests/test_original_suite.py` | **passes** |

## 2. Before the changes (baseline)

- `python test_rxlens.py` → passed (happy path only).
- `pytest test_rxlens.py` → **"no tests ran"** (function not named `test_*`).
- The 11 audit bugs were reproduced by probe scripts (see `PROJECT_AUDIT_REPORT.md` §4).

## 3. What is covered

| Area | Tests (file) |
|---|---|
| Brand/strength matching, misspellings, short names | `tests/test_bug_regressions.py` BUG-01/02 |
| Duplicate therapy, same-class duplication | BUG-03 |
| Allergy class / cross-reactivity / no false alert | BUG-04 |
| Unknown medicine never safe | BUG-05 |
| Unit price, liquid prices, constrained alternatives, unresolved products | BUG-06 |
| Advisor patient data, CLI lookup, dataset paths | BUG-07/08/09 |
| Topical alcohol false positive, real alcohol still flagged | BUG-10 |
| Prescription parsing noise, meal instructions, implausible frequency | BUG-11/12 |
| Registration, hashing, duplicates, weak password, invalid email, wrong password, missing/forged/revoked token, rate limit | `backend/tests/test_auth.py` |
| Family profiles, cross-user access (404), allergy/condition CRUD, medication resolve/misspelling/duplicates, report upload path-traversal name | `test_patients.py` |
| Text prescription, review required, confirm blocked, edit/re-match/add/confirm, wrong type (415), empty (400), oversized (413), corrupt image, **real Tesseract on PNG, JPEG, scanned PDF**, digital PDF text layer, Gemini selection + fallback (mocked) | `test_prescriptions.py` |
| Full 14-step workflow, unknown/misspelled names excluded, empty check (400), private checks/PDFs, medicine endpoints, DB failure → health "degraded", Alembic upgrade/downgrade, UTC timestamps | `test_safety_api.py` |
| Chunking, index not built, grounded evidence with citations, insufficient evidence, Gemini citation validation (mocked), Gemini failure fallback, missing API key, RAG endpoint | `test_rag.py` |
| API client token/401/422 handling, results never shown as "safe", AI label, review confirm rule, login error display | `frontend/src/__tests__/*` |

## 4. Manual end-to-end run (real servers)

Backend `uvicorn` on :8000 + Vite dev server on :5173; every call went through the Vite `/api` proxy (the browser's path). A JPEG prescription was generated with Pillow and uploaded.

| Step | Observed |
|---|---|
| Register / login | 201 / token issued |
| Profile: allergy penicillin, condition CKD, active med Warfarin 5 mg | 201 |
| Upload JPEG → OCR | engine `tesseract`, status `needs_review`; text read `4+0+1` for `1+0+1` (**real OCR error → led to BUG-12 fix**) |
| Extracted items | Ibuprofen 400mg (generic match, OCR 92.8 %), Moxacil 500mg (exact, amoxicillin, OCR 83.8 %); "Adv: drink plenty of water" ignored |
| Confirm before review | 422 (blocked) |
| Review + confirm | 200, medications created |
| Safety check | DDI warfarin + ibuprofen **Major**; allergy amoxicillin → penicillin (drug_class); condition ibuprofen/CKD (rule) + warfarin "renal" (contraindication text); RAG for warfarin+ibuprofen = insufficient evidence in monographs; alternatives for Moxacil: Amoxic ৳5.00 vs ৳6.79 (26.4 %) |
| PDF | 200, `application/pdf`, 2 pages, inspected visually (found BUG-13 timestamp issue → fixed) |
| RAG query "Which medicines interact with clopidogrel?" | grounded, extractive, cited clopidogrel monograph |
| Logout → `/auth/me` | 204 → 401 |

## 5. Verified later (2026-12-07) and remaining limits

- **Docker (verified):** stack built on Docker Desktop 29.10.1 (first build ≈ 10 min); `db`, `backend`, `frontend` all healthy; full workflow through http://localhost:8080 (Gemini OCR → review → confirm → safety check → PDF); data, uploads and RAG index survived `docker compose down` / `up`. This run found two bugs, both fixed: Gemini calls had no timeout, and the upload route ran OCR on the event loop, freezing the whole server.
- **Live Gemini (verified):** two real handwritten prescriptions read with `gemini-3.5-flash` (4/4 and 5/5 medicines found). Small misreads (`prosen` for Prosan, `mg` for `mcg`, `Kendical` for Kindical-DX) were flagged by the review step. `gemini-2.5-flash` is closed to new API users. Tesseract alone cannot read handwriting.
- **Browser UI (verified manually by the team):** register, profile, medications, prescription upload and review, safety check, PDF download.
- **Bugs found through real prescriptions and fixed:** letterhead lines treated as medicines; hyphenated brands (`Cardizem-SR`) not matched; Bangla digits/words (`১+০+১`, `প্রতিদিন`, `চলবে`); `after/before eat`; double strengths (`500mg/750mg`); strength-unaware fuzzy match (`prosen 50mg` → a contraceptive); the same prescription confirmed twice.
- **Not done:** load / performance testing.
