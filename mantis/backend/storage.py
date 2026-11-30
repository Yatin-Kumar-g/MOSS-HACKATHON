import logging
import os
from pathlib import Path

from fastapi import HTTPException
from pydantic import HttpUrl, TypeAdapter, ValidationError

BACKEND_DIR = Path(__file__).resolve().parent
UPLOADS_DIR = Path(os.getenv("UPLOADS_DIR", str(BACKEND_DIR / "uploads"))).resolve()

MEDIA_TYPES = {
    ".pdf": ("pdf", "application/pdf"),
    ".jpg": ("image", "image/jpeg"),
    ".jpeg": ("image", "image/jpeg"),
    ".png": ("image", "image/png"),
    ".gif": ("image", "image/gif"),
    ".webp": ("image", "image/webp"),
    ".mp4": ("video", "video/mp4"),
    ".mov": ("video", "video/quicktime"),
    ".webm": ("video", "video/webm"),
}


def uploaded_path(relative_path: str | None) -> Path | None:
    if not relative_path or not relative_path.startswith("uploads/"):
        return None
    path = (UPLOADS_DIR / relative_path.removeprefix("uploads/")).resolve()
    return path if path.parent == UPLOADS_DIR else None


def remove_upload(relative_path: str | None) -> None:
    path = uploaded_path(relative_path)
    if path:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logging.exception("Could not remove upload %s", path.name)


def external_link(url: str) -> str:
    try:
        parsed = TypeAdapter(HttpUrl).validate_python(url.strip())
    except ValidationError as exc:
        raise HTTPException(422, "Use a valid HTTP or HTTPS link.") from exc
    if parsed.username is not None or parsed.password is not None:
        raise HTTPException(422, "Support links must not contain credentials.")
    return str(parsed)
