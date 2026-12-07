"""Application settings, read from environment variables (and an optional .env file).

Every secret (SECRET_KEY, GEMINI_API_KEY, database password) comes from the
environment. Nothing secret is hard-coded. See .env.example for all options.
"""

from __future__ import annotations

import logging
import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = PROJECT_ROOT / "data"

log = logging.getLogger("rxlens.config")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"), env_file_encoding="utf-8", extra="ignore",
    )

    environment: str = Field("development", alias="ENVIRONMENT")
    database_url: str = Field(f"sqlite:///{(DATA_DIR / 'rxlens.db').as_posix()}", alias="DATABASE_URL")

    secret_key: str = Field("", alias="SECRET_KEY")
    access_token_expire_minutes: int = Field(60, alias="ACCESS_TOKEN_EXPIRE_MINUTES")
    jwt_algorithm: str = "HS256"

    cors_origins: str = Field("http://localhost:5173,http://127.0.0.1:5173", alias="CORS_ORIGINS")

    upload_dir: Path = Field(DATA_DIR / "uploads", alias="UPLOAD_DIR")
    max_upload_mb: int = Field(10, alias="MAX_UPLOAD_MB")

    medicine_csv: str = Field("", alias="MEDICINE_CSV")
    generic_csv: str = Field("", alias="GENERIC_CSV")

    # OCR: "auto" = Gemini Vision when GEMINI_API_KEY is set, otherwise Tesseract.
    ocr_engine: str = Field("auto", alias="OCR_ENGINE")
    tesseract_cmd: str = Field("", alias="TESSERACT_CMD")

    gemini_api_key: str = Field("", alias="GEMINI_API_KEY")
    gemini_model: str = Field("gemini-3.5-flash", alias="GEMINI_MODEL")

    chroma_dir: Path = Field(DATA_DIR / "chroma", alias="CHROMA_DIR")
    # "onnx" = all-MiniLM-L6-v2 sentence embeddings (downloads ~80 MB once)
    # "hash" = offline hashing embeddings (no download, lower quality; used by tests)
    embedding_backend: str = Field("onnx", alias="EMBEDDING_BACKEND")

    log_level: str = Field("INFO", alias="LOG_LEVEL")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"


def _dev_secret_key() -> str:
    """Development only: a random key stored in data/.dev_secret_key so logins survive restarts."""
    path = DATA_DIR / ".dev_secret_key"
    try:
        if path.exists():
            return path.read_text(encoding="utf-8").strip()
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        key = secrets.token_urlsafe(48)
        path.write_text(key, encoding="utf-8")
        return key
    except OSError:
        return secrets.token_urlsafe(48)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if not settings.secret_key:
        if settings.is_production:
            raise RuntimeError("SECRET_KEY must be set when ENVIRONMENT=production.")
        settings.secret_key = _dev_secret_key()
        log.warning("SECRET_KEY not set; using a generated development key (data/.dev_secret_key).")
    if len(settings.secret_key) < 32:
        raise RuntimeError("SECRET_KEY must be at least 32 characters long.")
    if settings.tesseract_cmd:
        import os
        os.environ.setdefault("TESSERACT_CMD", settings.tesseract_cmd)
    return settings
