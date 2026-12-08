"""Safe storage of uploaded files.

Security measures:
* file type decided from the file's first bytes ("magic numbers"), not its name;
* size limit (MAX_UPLOAD_MB);
* stored under a random UUID name inside UPLOAD_DIR/<user id>/ - the user's
  filename is never used as a path, so "../../" tricks are impossible.
"""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from backend.app.core.config import get_settings

ALLOWED_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "application/pdf": ".pdf",
}


def sniff_mime(head: bytes) -> str | None:
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head.startswith(b"%PDF-"):
        return "application/pdf"
    return None


async def read_validated_upload(file: UploadFile) -> tuple[bytes, str]:
    """Read an upload, enforce the size limit and allowed types. Returns (data, mime)."""
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The uploaded file is empty.")
    if len(data) > limit:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE,
                            f"File is larger than {get_settings().max_upload_mb} MB.")
    mime = sniff_mime(data[:16])
    if mime not in ALLOWED_TYPES:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                            "Only JPEG, PNG and PDF files are accepted.")
    return data, mime


def save_bytes(user_id: int, data: bytes, mime: str) -> str:
    """Write bytes under a random name; returns the stored relative name."""
    folder = Path(get_settings().upload_dir) / str(int(user_id))
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}{ALLOWED_TYPES[mime]}"
    (folder / name).write_bytes(data)
    return f"{int(user_id)}/{name}"


def resolve_stored(stored_name: str) -> Path:
    """Absolute path of a stored file, refusing anything outside UPLOAD_DIR."""
    root = Path(get_settings().upload_dir).resolve()
    path = (root / stored_name).resolve()
    if root not in path.parents or not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found.")
    return path


def delete_stored(stored_name: str | None) -> None:
    if not stored_name:
        return
    try:
        resolve_stored(stored_name).unlink(missing_ok=True)
    except HTTPException:
        pass


def safe_display_name(name: str | None) -> str:
    """Filename for display / download headers only."""
    base = Path(name or "file").name
    cleaned = "".join(ch for ch in base if ch.isalnum() or ch in "._- ")[:120]
    return cleaned or "file"
