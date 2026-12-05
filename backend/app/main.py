"""RxLens AI - FastAPI application entry point.

Start (from the project root folder):
    .venv\\Scripts\\python -m uvicorn backend.app.main:app --reload
API docs: http://127.0.0.1:8000/docs
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from backend.app.api.routes import auth, medicines, patients, prescriptions, safety
from backend.app.core.config import get_settings
from backend.app.core.logging import RequestLogMiddleware, configure_logging
from backend.app.database.session import engine
from backend.app.services import gemini_client
from backend.app.services.engine import get_core
from backend.app.services.rag_service import get_rag
from rxlens_knowledge import MEDICAL_DISCLAIMER
from rxlens_ocr import ocr_available

settings = get_settings()
configure_logging(settings.log_level)
log = logging.getLogger("rxlens")


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_core()  # load datasets once at startup instead of on the first request
    log.info("RxLens engines loaded. Gemini configured: %s", settings.gemini_configured)
    yield


app = FastAPI(
    title="RxLens AI API",
    version="1.0.0",
    description="Clinical decision-support API: prescriptions, PHR, DDI/allergy/condition screening, "
                "RAG evidence and price-ranked alternatives.\n\n" + MEDICAL_DISCLAIMER,
    lifespan=lifespan,
)
app.add_middleware(RequestLogMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    # Do not echo submitted values back (they may contain health data or passwords).
    errors = [{"loc": e.get("loc"), "msg": e.get("msg")} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.exception_handler(Exception)
async def unhandled_handler(request: Request, exc: Exception):
    log.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error."})


for router in (auth.router, patients.router, prescriptions.router, medicines.router, safety.router):
    app.include_router(router)


@app.get("/api/health", tags=["system"])
def health():
    db_ok = True
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "ok" if db_ok else "unavailable",
        "ocr_tesseract": ocr_available(),
        "gemini_configured": gemini_client.is_available(),
        "rag_index_chunks": get_rag().count(),
        "disclaimer": MEDICAL_DISCLAIMER,
    }
