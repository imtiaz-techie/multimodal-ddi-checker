# RxLens AI — Image- and Text-Based Prescription Consolidator and Drug-Drug Interaction Checker

SE-331 Software Engineering Design Capstone · Daffodil International University

## 🚀 Live demo

**[▶ Open RxLens AI](https://rxlens-ai-latest.onrender.com)**: register an account and try a safety check (e.g. *warfarin + aspirin*).

> Hosted on Render's free plan. After about 15 minutes without visitors the server sleeps, so the first visit can take up to a minute to load. The demo database is reset whenever the server restarts, so register again if your account is gone. This is a demo: do not upload real patient prescriptions. To run the full app yourself, use Docker ([DOCKER_GUIDE.md](DOCKER_GUIDE.md)).

RxLens AI reads Bangladeshi prescriptions (photo, PDF or typed text), maps local brand names to their generic ingredients, keeps a personal/family health record, screens for drug–drug interactions, duplicate therapy, allergy and condition risks, retrieves supporting monograph evidence (RAG), suggests cheaper **clinically equivalent** products, and exports a PDF summary.

> **Medical disclaimer.** RxLens AI is a clinical decision-support and information tool. It does not replace a licensed doctor or pharmacist. The absence of a warning does **not** mean a combination is safe.

## Features

- **Accounts & PHR** — registration/login (bcrypt + JWT), self and family profiles, allergies, diagnoses, medications (active/stopped), prescription history, medical report files. Each user sees only their own records.
- **Prescription OCR with mandatory review** — JPEG/PNG/PDF upload or pasted text → OpenCV preprocessing → Tesseract (offline) or Gemini Vision (optional) → per-line confidence → the user edits/confirms/excludes every line → only confirmed items are analysed.
- **Brand → generic matching** — exact brand, exact generic, then careful fuzzy matching with confidence; strength and dosage form select the exact product variant.
- **Safety engine** — curated DDI rules (graded), monograph text mentions (ungraded), duplicate ingredient and same-class duplication, allergy class/cross-reactivity, condition rules and contraindication text. Explicit states: known interaction / monograph mention / no interaction found *in available evidence* / insufficient evidence / unknown medicine.
- **RAG** — 5,592 chunks of `generic.csv` monographs, MiniLM embeddings in ChromaDB, drug-filtered retrieval, evidence selection, Gemini answers that must cite retrieved excerpts (or extractive answers offline), source links.
- **Price comparison** — same ingredient + strength + dosage form only, ranked by normalized unit price (per tablet / ml / g / vial).
- **PDF report** with patient, medicines, findings, evidence, prices, limitations and disclaimer.
- **English / বাংলা interface** — one-click language switch on every page. Safety results in Bangla use faithful translations of the curated rules and sentences built from the structured result, with the original English kept underneath; monograph excerpts and AI/RAG answers stay in the original English and are labelled.
- **Easy report** — plain-language Bangla or English report (summary, "what to do now", full findings) that can be printed or saved as PDF from the browser.

## Architecture

```
frontend/ (React + Vite)  ──/api──►  backend/app (FastAPI)
                                       ├─ api/routes      HTTP endpoints
                                       ├─ services        OCR, RAG, safety, PDF, Gemini, storage
                                       ├─ repositories    data access
                                       ├─ models/schemas  SQLAlchemy + Pydantic
                                       └─ uses the original engine modules:
rxlens_core.py      catalog, product resolution, alternatives, prices
rxlens_ddi.py       consolidation + safety engine
rxlens_ocr.py       OCR + prescription line parser
rxlens_text.py      shared normalization (strength, forms, salts, prices, HTML)
rxlens_knowledge.py curated rules, allergy classes, disclaimer
rxlens_advisor.py   report helper used by the CLI
phr_ui.py           original command-line interface (still works)
medicine.csv/ generic.csv/   bundled datasets
```
Database: PostgreSQL (Docker) or SQLite (local default), migrations with Alembic. Vector store: ChromaDB (embedded).

## Quick start

- **Without Docker (Windows):** see [SETUP_GUIDE.md](SETUP_GUIDE.md). Short version:
  ```powershell
  uv venv --python 3.12 .venv
  uv pip install --python .venv\Scripts\python.exe -r backend\requirements-dev.txt
  .venv\Scripts\python -m backend.app.cli init-db
  .venv\Scripts\python -m backend.app.cli ingest-rag
  .venv\Scripts\python -m uvicorn backend.app.main:app --reload      # terminal 1
  cd frontend; npm install; npm run dev                              # terminal 2 → http://localhost:5173
  ```
- **With Docker:** see [DOCKER_GUIDE.md](DOCKER_GUIDE.md): copy `.env.example` to `.env`, set `SECRET_KEY` and `POSTGRES_PASSWORD`, run `docker compose up -d --build`, open http://localhost:8080.

## Configuration

All settings are environment variables — see [.env.example](.env.example). `GEMINI_API_KEY` is optional; without it the app runs fully offline.

## Tests

```powershell
.venv\Scripts\python -m pytest       # 80 tests (engine, regressions, API, OCR, RAG)
cd frontend; npm test                # 11 tests
```
Results: [TEST_REPORT.md](TEST_REPORT.md).

## Documentation

| File | Content |
|---|---|
| [PROJECT_AUDIT_REPORT.md](PROJECT_AUDIT_REPORT.md) | Original audit (before changes) + status after repair |
| [PROPOSAL_COMPLIANCE_MATRIX.md](PROPOSAL_COMPLIANCE_MATRIX.md) | Requirement-by-requirement status |
| [IMPLEMENTATION_LOG.md](IMPLEMENTATION_LOG.md) | Every bug fix and feature, with tests |
| [PROJECT_CHANGELOG.md](PROJECT_CHANGELOG.md) | Version history |
| [SETUP_GUIDE.md](SETUP_GUIDE.md) | Local setup on Windows |
| [DOCKER_GUIDE.md](DOCKER_GUIDE.md) | Docker basics and deployment |
| [TEST_REPORT.md](TEST_REPORT.md) | Test results |

## Known limitations

- Graded DDI rules cover only 7 curated pairs; other interactions appear as ungraded monograph mentions. A licensed, graded DDI database is needed for broad coverage.
- Handwriting is read by Gemini Vision (tested on two real handwritten prescriptions); misreads happen, so every line must be reviewed before use.
- Prices are a snapshot of the bundled dataset.

## Command-line interface (original)

```powershell
.venv\Scripts\python phr_ui.py
```

## Team Contributions

- **Md. Shah Imtiaz (`imtiaz-techie`)** — Clinical & Price Synthesis Layer (`rxlens_advisor.py`), brand-to-generic catalog and safety engine (`rxlens_core.py`, `rxlens_ddi.py`, `rxlens_text.py`, `rxlens_knowledge.py`), RAG evidence pipeline, safety-check and PDF report services, Docker deployment, documentation, repository architecture and branch/PR integration.
- **Most. Kamrun Nahar (`kakoli01`)** — Prescription Line Parsing & OCR Preprocessing (`rxlens_ocr.py`), prescription upload / OCR review workflow in the backend, and the automated test suites (`test_rxlens.py`, `tests/`, `backend/tests/`).
- **Marufa Tasnim (`tasnim501`)** — Personal Health Record (`PHRManager`), interactive CLI (`phr_ui.py`), backend foundation (database models, authentication, patient health-record API) and the React web frontend.

## License

MIT — see [LICENSE](LICENSE).
