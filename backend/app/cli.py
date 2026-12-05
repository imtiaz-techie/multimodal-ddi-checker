"""Management commands. Run from the project root:

    .venv\\Scripts\\python -m backend.app.cli init-db        # create / upgrade database tables
    .venv\\Scripts\\python -m backend.app.cli ingest-rag     # build the RAG evidence index (one time)
    .venv\\Scripts\\python -m backend.app.cli status         # show configuration status
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path


def init_db() -> None:
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(cfg, "head")
    print("Database is up to date.")


def ingest_rag(reset: bool, limit: int | None) -> None:
    from backend.app.services.engine import get_core
    from backend.app.services.rag_service import get_rag

    rag = get_rag()
    if reset:
        import chromadb

        client = chromadb.PersistentClient(path=rag.persist_dir)
        try:
            client.delete_collection(rag.collection_name)
        except Exception:
            pass
        rag._collection = None
    start = time.time()
    print(f"Building evidence index with '{rag.backend}' embeddings in {rag.persist_dir} ...")
    count = rag.ingest(get_core().gen_df, limit=limit)
    print(f"Indexed {count} chunks in {time.time() - start:.0f} s. Collection size: {rag.count()}")


def status() -> None:
    from backend.app.core.config import get_settings
    from backend.app.services.rag_service import get_rag
    from rxlens_ocr import ocr_available

    s = get_settings()
    print(f"Environment        : {s.environment}")
    print(f"Database           : {s.database_url.split('@')[-1]}")
    print(f"Tesseract OCR      : {'available' if ocr_available() else 'NOT FOUND (set TESSERACT_CMD)'}")
    print(f"Gemini API key     : {'configured' if s.gemini_configured else 'not set (offline fallbacks used)'}")
    print(f"RAG index chunks   : {get_rag().count()} ({s.embedding_backend} embeddings)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m backend.app.cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init-db")
    rag = sub.add_parser("ingest-rag")
    rag.add_argument("--reset", action="store_true", help="delete and rebuild the index")
    rag.add_argument("--limit", type=int, default=None, help="index only the first N chunks (testing)")
    sub.add_parser("status")
    args = parser.parse_args(argv)
    if args.cmd == "init-db":
        init_db()
    elif args.cmd == "ingest-rag":
        ingest_rag(args.reset, args.limit)
    else:
        status()
    return 0


if __name__ == "__main__":
    sys.exit(main())
