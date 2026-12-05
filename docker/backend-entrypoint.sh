#!/bin/sh
# Runs on every backend container start:
#   1. apply database migrations (safe to repeat)
#   2. seed the RAG index into the persistent volume the first time
#   3. start the API server
set -e

echo "[entrypoint] applying database migrations..."
python -m backend.app.cli init-db

if [ -z "$(ls -A "$CHROMA_DIR" 2>/dev/null)" ] && [ -n "$(ls -A /app/rag_seed 2>/dev/null)" ]; then
  echo "[entrypoint] seeding evidence index into $CHROMA_DIR ..."
  cp -r /app/rag_seed/. "$CHROMA_DIR"/
fi

exec "$@"
