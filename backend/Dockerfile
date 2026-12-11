# RxLens AI backend image (FastAPI + Tesseract OCR + ChromaDB RAG)
# Build context is the PROJECT ROOT (see docker-compose.yml) because the backend
# imports the original engine modules (rxlens_*.py) and the CSV datasets.

# ---------- base: OS packages + Python dependencies --------------------------
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/home/rxlens

# Tesseract OCR engine + English data; libglib is needed by OpenCV.
RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng libglib2.0-0 \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 1000 rxlens

WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
# Long timeout + retries for slow connections; the BuildKit cache mount keeps
# already-downloaded wheels between attempts so a retry does not start from zero.
RUN --mount=type=cache,id=pip-cache,target=/root/.cache/pip \
    PIP_NO_CACHE_DIR=0 pip install --default-timeout=180 --retries 10 -r backend/requirements.txt

# ---------- ragseed: build the evidence index once ---------------------------
# Only the files the index depends on are copied here, so ordinary code changes
# do NOT rebuild the index (which takes several minutes).
FROM base AS ragseed
ARG BAKE_RAG_INDEX=true
COPY rxlens_*.py ./
COPY medicine.csv/ medicine.csv/
COPY generic.csv/ generic.csv/
COPY backend/__init__.py backend/
COPY backend/app/__init__.py backend/app/cli.py backend/app/
COPY backend/app/core/ backend/app/core/
COPY backend/app/services/__init__.py backend/app/services/engine.py backend/app/services/rag_service.py \
     backend/app/services/gemini_client.py backend/app/services/
RUN mkdir -p /seed /home/rxlens/.cache \
 && if [ "$BAKE_RAG_INDEX" = "true" ]; then \
      CHROMA_DIR=/seed SECRET_KEY=build-only-placeholder-not-used-at-runtime-0000 \
      python -m backend.app.cli ingest-rag ; \
    fi

# ---------- final runtime image ----------------------------------------------
FROM base AS final

COPY --chown=rxlens:rxlens rxlens_*.py phr_ui.py ./
COPY --chown=rxlens:rxlens medicine.csv/ medicine.csv/
COPY --chown=rxlens:rxlens generic.csv/ generic.csv/
COPY --chown=rxlens:rxlens backend/ backend/
COPY --chown=rxlens:rxlens docker/backend-entrypoint.sh /usr/local/bin/backend-entrypoint.sh
# pre-built index + the downloaded embedding model (needed again at query time)
COPY --from=ragseed --chown=rxlens:rxlens /seed /app/rag_seed
COPY --from=ragseed --chown=rxlens:rxlens /home/rxlens/.cache /home/rxlens/.cache
RUN sed -i 's/\r$//' /usr/local/bin/backend-entrypoint.sh \
 && chmod +x /usr/local/bin/backend-entrypoint.sh \
 && mkdir -p /data/uploads /data/chroma \
 && chown -R rxlens:rxlens /data /app /home/rxlens

USER rxlens

ENV CHROMA_DIR=/data/chroma \
    UPLOAD_DIR=/data/uploads \
    TESSERACT_CMD=/usr/bin/tesseract

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4).status == 200 else 1)"

ENTRYPOINT ["backend-entrypoint.sh"]
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
