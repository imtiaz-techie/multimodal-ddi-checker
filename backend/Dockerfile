# RxLens AI backend image (FastAPI + Tesseract OCR + ChromaDB RAG)
# Build context is the PROJECT ROOT (see docker-compose.yml) because the backend
# imports the original engine modules (rxlens_*.py) and the CSV datasets.
FROM python:3.12-slim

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
RUN pip install -r backend/requirements.txt

COPY --chown=rxlens:rxlens rxlens_*.py phr_ui.py ./
COPY --chown=rxlens:rxlens medicine.csv/ medicine.csv/
COPY --chown=rxlens:rxlens generic.csv/ generic.csv/
COPY --chown=rxlens:rxlens backend/ backend/
COPY --chown=rxlens:rxlens docker/backend-entrypoint.sh /usr/local/bin/backend-entrypoint.sh
RUN sed -i 's/\r$//' /usr/local/bin/backend-entrypoint.sh \
 && chmod +x /usr/local/bin/backend-entrypoint.sh \
 && mkdir -p /data/uploads /data/chroma /app/rag_seed \
 && chown -R rxlens:rxlens /data /app

USER rxlens

# Download the embedding model and pre-build the evidence index from the public
# generic.csv at build time (takes several minutes, once). It is copied into the
# chroma volume on first start. Use --build-arg BAKE_RAG_INDEX=false to skip.
ARG BAKE_RAG_INDEX=true
RUN if [ "$BAKE_RAG_INDEX" = "true" ]; then \
      CHROMA_DIR=/app/rag_seed SECRET_KEY=build-only-placeholder-not-used-at-runtime-0000 \
      python -m backend.app.cli ingest-rag ; \
    fi

ENV CHROMA_DIR=/data/chroma \
    UPLOAD_DIR=/data/uploads \
    TESSERACT_CMD=/usr/bin/tesseract

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4).status == 200 else 1)"

ENTRYPOINT ["backend-entrypoint.sh"]
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
