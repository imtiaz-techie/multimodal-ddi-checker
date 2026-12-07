# RxLens AI — Setup Guide (Windows + VS Code, without Docker)

This guide assumes no terminal experience. Every command is for **PowerShell**.

## 0. What you need installed

| Tool | Check (type in PowerShell) | If missing |
|---|---|---|
| Python 3.12 | `py -3.12 --version` | Install with `uv` (below) or from python.org (tick "Add to PATH") |
| uv (fast Python installer) | `uv --version` | `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 \| iex"` |
| Node.js 20.19+ or 22+ | `node --version` | https://nodejs.org (LTS) |
| Tesseract OCR | `& "C:\Program Files\Tesseract-OCR\tesseract.exe" --version` | https://github.com/UB-Mannheim/tesseract/wiki (default folder) |
| Git | `git --version` | https://git-scm.com |

> Do **not** use Python 3.14 for this project. Some libraries (ChromaDB, onnxruntime) are pinned and tested for 3.12.

## 1. Open the correct folder

1. Open VS Code → **File → Open Folder…**
2. Choose the folder that contains `README.md`, `rxlens_core.py`, `backend` and `frontend`:
   `C:\Users\<you>\Downloads\multimodal-ddi-checker-main (1)\multimodal-ddi-checker-main`
3. Open a terminal: **Terminal → New Terminal**. It opens *in this folder* — check that the prompt ends with `multimodal-ddi-checker-main>`.

All commands below are run in this **project root** terminal unless a step says otherwise.

## 2. Create the Python virtual environment (once)

A virtual environment (`.venv`) is a private copy of Python just for this project, so its libraries never clash with others.

```powershell
uv python install 3.12
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -r backend\requirements-dev.txt
```

(Without uv: `py -3.12 -m venv .venv` then `.venv\Scripts\python -m pip install -r backend\requirements-dev.txt`.)

VS Code: press `Ctrl+Shift+P` → "Python: Select Interpreter" → choose `.venv`. (`.vscode/settings.json` already points to it.)

## 3. Configure environment variables

```powershell
Copy-Item .env.example .env
notepad .env
```

For local use you can leave everything as it is:
- `SECRET_KEY` empty → a development key is generated in `data\.dev_secret_key`.
- `GEMINI_API_KEY` empty → the app runs offline (Tesseract OCR, extractive evidence).

**To enable Gemini:** create a key at https://aistudio.google.com/app/apikey and put it after `GEMINI_API_KEY=` in `.env`. Never paste the key into code or commit `.env` (it is in `.gitignore`).

## 4. Initialize the database (once, and after pulling new migrations)

```powershell
.venv\Scripts\python -m backend.app.cli init-db
```
This creates `data\rxlens.db` (SQLite) with all tables using the Alembic migrations.

## 5. Build the evidence (RAG) index (once, ~6 minutes)

```powershell
.venv\Scripts\python -m backend.app.cli ingest-rag
.venv\Scripts\python -m backend.app.cli status
```
The first run downloads the 80 MB embedding model. `status` should show `RAG index chunks : 5592`.

## 6. Start the backend (terminal 1)

```powershell
.venv\Scripts\python -m uvicorn backend.app.main:app --reload --port 8000
```
Leave it running. Check http://127.0.0.1:8000/api/health and the API docs at http://127.0.0.1:8000/docs.

## 7. Start the frontend (terminal 2)

Click the **+** in the VS Code terminal panel to open a second terminal, then:

```powershell
cd frontend
npm install        # first time only
npm run dev
```
Open **http://localhost:5173** in your browser.

## 8. Manual test checklist (please do this once)

1. Register an account → you land on *Health profile*.
2. Add allergy `penicillin` and condition `chronic kidney disease`.
3. *Medications*: add `Warfarin`. Try `Sec1o` → you should get suggestions.
4. *Prescriptions*: paste `Tab. Ibuprofen 400mg 1+0+1 x 5 days` and `Cap. Moxacil 500mg 1+1+1` (two lines) → Extract.
5. On the review page confirm both lines → *Confirm prescription*.
6. Run the safety check → expect a **Major** warfarin + ibuprofen alert, a penicillin allergy alert for Moxacil and a kidney warning.
7. Click *Download PDF report*.
8. Upload a photo of a printed prescription and review the extracted lines.

## 9. Run the tests

```powershell
.venv\Scripts\python -m pytest          # 80 Python tests
cd frontend; npm test; cd ..            # 11 frontend tests
```

## 10. Optional: use PostgreSQL locally

Install PostgreSQL 16, create a database `rxlens`, then in `.env`:
`DATABASE_URL=postgresql+psycopg://postgres:YOURPASSWORD@localhost:5432/rxlens`
and run step 4 again. Run the API tests against it with
`$env:RXLENS_TEST_DATABASE_URL="postgresql+psycopg://..."; .venv\Scripts\python -m pytest backend/tests`
(use an empty test database — the tests write rows).

## 11. Command-line tool (original interface, still works)

```powershell
.venv\Scripts\python phr_ui.py
```

## Troubleshooting

| Problem | Fix |
|---|---|
| `No module named ...` | You are not using `.venv`. Run commands with `.venv\Scripts\python`. |
| `Tesseract OCR is not installed` | Install Tesseract, or set `TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe` in `.env`. |
| Frontend shows "Backend not reachable" | Terminal 1 (backend) must be running on port 8000. |
| `localhost:5173` refuses | Use `http://localhost:5173` (not 127.0.0.1); Vite listens on localhost. |
| `npm install` fails on Node 18 | Install Node 22 LTS. |
| RAG index shows 0 | Run step 5. |
| Port already in use | `Get-NetTCPConnection -LocalPort 8000` to find it, or start uvicorn with `--port 8001` and set `$env:VITE_API_PROXY="http://127.0.0.1:8001"` before `npm run dev`. |
| `SECRET_KEY must be at least 32 characters` | Generate one: `.venv\Scripts\python -c "import secrets; print(secrets.token_urlsafe(48))"`. |
