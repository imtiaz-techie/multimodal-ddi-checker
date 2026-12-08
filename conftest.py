"""Test-wide environment. Loaded by pytest before any test module.

Tests never touch real data: database, uploads and vector store go to a temporary
folder, the Gemini key is blanked (tests mock it where needed) and embeddings use
the offline hashing backend.
"""

import os
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="rxlens-tests-"))
os.environ.update({
    "ENVIRONMENT": "test",
    # Set RXLENS_TEST_DATABASE_URL to run the API tests against PostgreSQL instead.
    "DATABASE_URL": os.environ.get("RXLENS_TEST_DATABASE_URL") or f"sqlite:///{(_TMP / 'test.db').as_posix()}",
    "UPLOAD_DIR": str(_TMP / "uploads"),
    "CHROMA_DIR": str(_TMP / "chroma"),
    "EMBEDDING_BACKEND": "hash",
    "GEMINI_API_KEY": "",
    "OCR_ENGINE": "auto",
    "SECRET_KEY": "test-secret-key-that-is-long-enough-for-hs256-0123456789",
    "RXLENS_PHR_PATH": str(_TMP / "phr.json"),
    "LOG_LEVEL": "WARNING",
})
TEST_TMP_DIR = _TMP
