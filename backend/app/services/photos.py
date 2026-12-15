"""Xodim rasmini HEMIS'dan olib, tizimning o'zida saqlash.

Brauzer rasmni to'g'ridan-to'g'ri HEMIS'dan yuklaganda ishlamay qolardi: HEMIS ba'zan http yoki
nisbiy manzil beradi, https sahifa esa bunday rasmni bloklaydi. Endi server rasmni bir marta yuklab
oladi, tekshiradi, kichraytiradi va /api/v1/users/{id}/photo orqali beradi.
"""

import hashlib
import io
import logging
from urllib.parse import urljoin, urlsplit

import httpx
from PIL import Image, UnidentifiedImageError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.user import User
from app.models.user_photo import UserPhoto

logger = logging.getLogger(__name__)

MAX_DOWNLOAD = 5 * 1024 * 1024
MAX_PIXELS = 40_000_000  # "dekompressiya bombasi"dan himoya
SIZE = 320  # avatar eng kattasi 72px; retina ekran uchun zaxira bilan
FORMATS = {"JPEG", "PNG", "WEBP", "GIF", "BMP"}


class PhotoError(Exception):
    pass


def _hemis_hosts() -> list[str]:
    hosts = [urlsplit(u).hostname for u in (settings.hemis_base_url, settings.hemis_rest_base_url) if u]
    return [h.lower() for h in hosts if h]


def _allowed(host: str | None) -> bool:
    """Faqat HEMIS domeni va uning qo'shni subdomenlari (hemis.xiuedu.uz, student.xiuedu.uz ...)."""
    if not host:
        return False
    host = host.lower()
    for hemis in _hemis_hosts():
        parent = ".".join(hemis.split(".")[-2:])
        if host == hemis or host == parent or host.endswith("." + parent):
            return True
    return False


def resolve(url: str | None) -> str | None:
    """HEMIS bergan manzilni to'liq https/http manzilga aylantiradi; nisbiy yo'l HEMIS manziliga ulanadi."""
    url = (url or "").strip()
    if not url or url.startswith("data:"):
        return None
    if not urlsplit(url).scheme:
        base = settings.hemis_rest_base_url or settings.hemis_base_url
        if not base:
            return None
        parts = urlsplit(base)
        url = urljoin(f"{parts.scheme}://{parts.netloc}/", url)
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not _allowed(parts.hostname):
        return None
    return url


def _download(url: str, timeout: float) -> bytes:
    headers = {"Accept": "image/*"}
    rest_host = urlsplit(settings.hemis_rest_base_url or "").hostname
    if settings.hemis_api_token and rest_host and urlsplit(url).hostname == rest_host:
        headers["Authorization"] = f"Bearer {settings.hemis_api_token}"  # token faqat REST'ning o'z domeniga
    try:
        with httpx.stream("GET", url, timeout=timeout, follow_redirects=True, headers=headers) as response:
            if response.status_code != 200:
                raise PhotoError(f"HTTP {response.status_code}")
            if not _allowed(response.url.host):
                raise PhotoError("boshqa domenga yo'naltirildi")
            body = bytearray()
            for chunk in response.iter_bytes():
                body += chunk
                if len(body) > MAX_DOWNLOAD:
                    raise PhotoError("fayl juda katta")
            return bytes(body)
    except httpx.HTTPError as exc:
        raise PhotoError(type(exc).__name__) from exc


def normalize(raw: bytes) -> bytes:
    """Rasm ekanini tekshiradi, kvadrat qilib kesadi va qayta JPEG'ga yozadi (EXIF va boshqa qo'shimchalar tushib qoladi)."""
    try:
        with Image.open(io.BytesIO(raw)) as image:
            if image.format not in FORMATS:
                raise PhotoError(f"rasm turi qabul qilinmaydi: {image.format}")
            if image.width * image.height > MAX_PIXELS:
                raise PhotoError("rasm o'lchami juda katta")
            image.seek(0)
            picture = image.convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise PhotoError("fayl rasm emas") from exc
    side = min(picture.size)
    left, top = (picture.width - side) // 2, max(0, (picture.height - side) // 4)  # yuz odatda yuqoriroqda
    picture = picture.crop((left, top, left + side, top + side))
    picture.thumbnail((SIZE, SIZE), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    picture.save(out, "JPEG", quality=85, optimize=True, progressive=True)
    return out.getvalue()


def refresh_photo(db: Session, user: User, candidates: list[str | None], *, timeout: float = 8) -> bool:
    """Birinchi ishlagan manzildagi rasmni saqlaydi. Manzil o'zgarmagan bo'lsa qayta yuklamaydi.
    Xato bo'lsa eski rasm qoladi: sinxronlash rasm uchun to'xtamaydi."""
    urls = list(dict.fromkeys(u for u in (resolve(c) for c in candidates) if u))
    if not urls:
        return False
    current = db.get(UserPhoto, user.id)
    if current is not None and user.photo_version and current.source_url == urls[0]:
        return False
    for url in urls:
        try:
            content = normalize(_download(url, timeout))
        except PhotoError as exc:
            logger.warning("Rasm olinmadi (user=%s, %s): %s", user.id, urlsplit(url).netloc, exc)
            continue
        if current is None:
            current = UserPhoto(user_id=user.id, content=content, source_url=url[:500])
            db.add(current)
            db.flush()
        else:
            current.content, current.source_url = content, url[:500]
        user.photo_version = hashlib.sha256(content).hexdigest()[:16]
        return True
    return False
