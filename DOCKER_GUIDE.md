# RxLens AI — Docker Guide

> **Status (verified 2026-12-07, Windows 11, Docker Desktop 29.10.1):** first build ≈ 10 min; `db`, `backend` and `frontend` all become `healthy`; the full workflow (register → photo upload with Gemini → review → confirm → safety check → PDF) works at http://localhost:8080; data, uploads and the RAG index survive `docker compose down` / `up`.

## 1. Docker basics (5-minute version)

| Word | Meaning |
|---|---|
| **Image** | A packaged, read-only snapshot of an app plus everything it needs (OS libraries, Python, Tesseract…). Built from a `Dockerfile`. |
| **Container** | A running copy of an image. You can stop/delete it; the image stays. |
| **Dockerfile** | The recipe for an image (start from `python:3.12-slim`, install packages, copy code…). |
| **Volume** | Storage that lives outside the container, so data survives restarts and rebuilds. |
| **Docker Compose** | One file (`docker-compose.yml`) that starts several containers together and connects them on a private network. |
| **Port mapping** `8080:80` | "Host port 8080 → container port 80". Your browser uses the left number. |

Why Docker here: the app needs Python 3.12, Tesseract, PostgreSQL and Node. Docker makes all of that one command on any computer.

## 2. What runs

```
browser ──► frontend (nginx, :8080) ──/api──► backend (FastAPI, :8000) ──► db (PostgreSQL)
                                                   │
                                                   ├─ volume uploads  (prescription & report files)
                                                   └─ volume chroma   (RAG vector index, ChromaDB embedded)
db ── volume pgdata (all user and health data)
```

| Service | Image | Exposed to | Health check |
|---|---|---|---|
| `db` | `postgres:16-alpine` | Docker network only | `pg_isready` |
| `backend` | built from `backend/Dockerfile` | `127.0.0.1:8000` (this computer only, for `/docs`) | `GET /api/health` |
| `frontend` | built from `frontend/Dockerfile` | `0.0.0.0:8080` | `wget /` |

ChromaDB runs **inside** the backend (embedded mode), so no separate vector-database container is needed.

Startup order: `db` healthy → `backend` (runs `alembic upgrade head`, copies the pre-built RAG index into the `chroma` volume on first start, then starts uvicorn) → `frontend`.

## 3. Secrets

- Secrets come only from `.env` (not committed) and are passed as environment variables at **runtime**. Nothing secret is copied into an image (`.dockerignore` excludes `.env`, `data/`, `.git`, `.venv`).
- `SECRET_KEY` and `POSTGRES_PASSWORD` are **required**; compose stops with an error if they are missing. The backend also refuses to start in production without `SECRET_KEY`.
- `GEMINI_API_KEY` is optional.

## 4. Run it (Windows)

1. Install **Docker Desktop**: https://www.docker.com/products/docker-desktop/ (enable WSL 2 when asked, restart Windows). Start Docker Desktop and wait until it says "Engine running".
2. Open the project root folder in VS Code and a PowerShell terminal (see `SETUP_GUIDE.md` §1).
3. Create `.env`:
   ```powershell
   Copy-Item .env.example .env
   .venv\Scripts\python -c "import secrets; print(secrets.token_urlsafe(48))"
   notepad .env
   ```
   Paste the printed value after `SECRET_KEY=` and choose a `POSTGRES_PASSWORD`. Save.
4. Build and start (first build ≈ 10–15 min: it downloads the embedding model and pre-builds the 5,592-chunk RAG index):
   ```powershell
   docker compose up -d --build
   docker compose ps
   ```
   Wait until all three show `healthy`.
5. Open **http://localhost:8080**. API docs: http://localhost:8000/docs.

Faster build without the pre-built index: `docker compose build --build-arg BAKE_RAG_INDEX=false backend`, then after start:
`docker compose exec backend python -m backend.app.cli ingest-rag`.

## 5. Everyday commands

| Task | Command |
|---|---|
| See logs | `docker compose logs -f backend` |
| Stop (keep data) | `docker compose down` |
| Start again | `docker compose up -d` |
| Rebuild after code changes | `docker compose up -d --build` |
| Status / config | `docker compose exec backend python -m backend.app.cli status` |
| Smoke-test the running API | `Invoke-RestMethod http://localhost:8000/api/health` |
| **Delete all data** (irreversible) | `docker compose down -v` |

## 6. Verify persistence

1. Register a user and add an allergy at http://localhost:8080.
2. `docker compose down` then `docker compose up -d`.
3. Log in again — the allergy must still be there (it is stored in the `pgdata` volume). Uploaded files survive in `uploads`.

## 7. Public link (share with teammates)

A Cloudflare quick tunnel gives a temporary `https://…trycloudflare.com` link (no account needed):

```powershell
docker compose --profile online up -d
docker compose logs tunnel | Select-String trycloudflare.com
```

- Works only while this computer and Docker Desktop are running.
- The link changes whenever the `tunnel` container restarts. Run the second command again to get the new one.
- Anyone with the link can open the app and register. Stop sharing with `docker compose stop tunnel`.

## 8. Troubleshooting

| Symptom | Fix |
|---|---|
| `Set SECRET_KEY in .env` | `.env` is missing or the value is empty. |
| backend `unhealthy` | `docker compose logs backend`. Common: wrong `POSTGRES_PASSWORD` after the db volume was created with another one → use the original password or `docker compose down -v` (deletes data). |
| Port 8080 or 8000 in use | Change the left side of the port mapping in `docker-compose.yml`, e.g. `"8081:80"`, and add it to `CORS_ORIGINS`. |
| Build fails on `ingest-rag` (no internet) | Build with `--build-arg BAKE_RAG_INDEX=false`. |
| Uploads > 10 MB rejected | Intended; change `MAX_UPLOAD_MB` and `client_max_body_size` in `frontend/nginx.conf` together. |
