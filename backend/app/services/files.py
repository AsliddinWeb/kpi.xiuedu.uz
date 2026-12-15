"""Yuklangan hujjatlarni tekshirish va saqlash."""

import hashlib
import io
import re
import unicodedata
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path

from fastapi import HTTPException, Request, UploadFile
from fastapi.responses import FileResponse

from app.core.i18n import get_locale, t

MAX_FILE_SIZE = 20 * 1024 * 1024
MAX_FILES = 10

_OFFICE = "application/vnd.openxmlformats-officedocument."
CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".docx": f"{_OFFICE}wordprocessingml.document",
    ".xlsx": f"{_OFFICE}spreadsheetml.sheet",
    ".pptx": f"{_OFFICE}presentationml.presentation",
}
INLINE_TYPES = {"application/pdf", "image/jpeg", "image/png", "image/webp"}
IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")
_OFFICE_ROOT = {".docx": "word/", ".xlsx": "xl/", ".pptx": "ppt/"}


@dataclass
class StoredFile:
    path: str
    original_filename: str
    content_type: str
    size_bytes: int
    sha256: str


def safe_filename(name: str | None) -> str:
    """Faqat ko'rsatish uchun: yo'l bo'laklari va boshqaruv belgilari olib tashlanadi."""
    name = unicodedata.normalize("NFC", name or "").replace("\\", "/").split("/")[-1]
    name = re.sub(r"[\x00-\x1f\x7f‎‏‪-‮⁦-⁩<>:\"|?*]", "", name).strip(". ")
    if len(name) > 200:
        stem, dot, ext = name.rpartition(".")
        name = f"{stem[:190]}{dot}{ext[:9]}"
    return name or "fayl"


def _matches(ext: str, data: bytes) -> bool:
    """Fayl ichi kengaytmasiga mosmi (kengaytmani o'zgartirib zararli fayl yuborishning oldini oladi)."""
    if ext == ".pdf":
        return b"%PDF-" in data[:1024]
    if ext in (".jpg", ".jpeg"):
        return data.startswith(b"\xff\xd8\xff")
    if ext == ".png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if ext == ".webp":
        return data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    try:
        names = zipfile.ZipFile(io.BytesIO(data)).namelist()
    except zipfile.BadZipFile:
        return False
    return (
        "[Content_Types].xml" in names
        and any(n.startswith(_OFFICE_ROOT[ext]) for n in names)
        and not any(n.lower().endswith("vbaproject.bin") for n in names)
    )


async def read_checked(upload: UploadFile, request: Request, *, allowed=tuple(CONTENT_TYPES), max_size=MAX_FILE_SIZE) -> tuple[str, bytes]:
    locale = get_locale(request)
    ext = Path(safe_filename(upload.filename)).suffix.lower()
    if ext not in allowed:
        raise HTTPException(status_code=400, detail=t("file_type_not_allowed", locale))
    data = await upload.read(max_size + 1)
    if len(data) > max_size:
        raise HTTPException(status_code=413, detail=t("file_too_large", locale))
    if not data or not _matches(ext, data):
        raise HTTPException(status_code=400, detail=t("file_content_mismatch", locale, name=safe_filename(upload.filename)))
    return ext, data


async def store_upload(upload: UploadFile, directory: Path, request: Request) -> StoredFile:
    ext, data = await read_checked(upload, request)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{uuid.uuid4().hex}{ext}"
    path.write_bytes(data)
    return StoredFile(str(path), safe_filename(upload.filename), CONTENT_TYPES[ext], len(data), hashlib.sha256(data).hexdigest())


def file_response(path: str, filename: str, request: Request, *, inline: bool = False) -> FileResponse:
    """Faqat PDF va rasm brauzerda ochiladi, qolgani yuklab olinadi."""
    target = Path(path)
    if not target.is_file():
        raise HTTPException(status_code=404, detail=t("file_not_found", get_locale(request)))
    media_type = CONTENT_TYPES.get(target.suffix.lower(), "application/octet-stream")
    show = inline and media_type in INLINE_TYPES
    headers = {"Cache-Control": "private, no-store"}
    if show:
        # O'zimizning sahifadagi oldindan ko'rish oynasida (iframe) ochilishi uchun.
        headers["X-Frame-Options"] = "SAMEORIGIN"
        headers["Content-Security-Policy"] = (
            "default-src 'none'; img-src 'self'; object-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'self'"
        )
    return FileResponse(
        target, filename=filename, media_type=media_type, headers=headers,
        content_disposition_type="inline" if show else "attachment",
    )
