import base64
import hashlib
import hmac
import re
import secrets
import struct
import time
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote, urlencode

import bcrypt
import jwt
from cryptography.fernet import Fernet

from app.core.config import settings

JWT_ISSUER = "xiu-kpi"
PASSWORD_MIN_LENGTH = 12


# --- parol


def _prehash(password: str) -> bytes:
    # bcrypt 72 baytdan keyingisini o'qimaydi; uzun parollar uchun avval SHA-256.
    raw = password.encode("utf-8")
    return raw if len(raw) <= 72 else base64.b64encode(hashlib.sha256(raw).digest())


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_prehash(password), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(_prehash(password), password_hash.encode("utf-8"))
    except ValueError:
        return False


# Mavjud bo'lmagan email uchun ham bcrypt ishlatiladi - javob vaqtidan hisob borligini bilib bo'lmaydi.
_DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


def burn_password_check(password: str) -> None:
    verify_password(password, _DUMMY_HASH)


def password_problem(password: str, *identity: str | None) -> str | None:
    """Parol siyosati. Muammo bo'lsa i18n kaliti, aks holda None."""
    if len(password) < PASSWORD_MIN_LENGTH:
        return "password_too_short"
    classes = sum(bool(re.search(p, password)) for p in (r"[a-zа-яё]", r"[A-ZА-ЯЁ]", r"\d", r"[^\w\s]|_"))
    if classes < 3 or len(set(password)) < 6:
        return "password_too_simple"
    lowered = password.lower()
    for value in identity:
        for part in re.split(r"[@.\s_-]+", (value or "").lower()):
            if len(part) >= 4 and part in lowered:
                return "password_contains_identity"
    return None


# --- access token (qisqa umrli JWT, sessiyaga bog'langan)


def create_access_token(user_id: int, session_id: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id), "sid": session_id, "type": "access", "iss": JWT_ISSUER, "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_access_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def create_challenge_token(user_id: int) -> str:
    """Parol to'g'ri, 2-bosqich kutilmoqda: faqat TOTP endpointlarida ishlaydi."""
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "type": "2fa", "iss": JWT_ISSUER, "iat": now, "exp": now + timedelta(minutes=5)}
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_token(token: str) -> dict[str, Any]:
    return jwt.decode(
        token, settings.jwt_secret, algorithms=["HS256"], issuer=JWT_ISSUER,
        options={"require": ["exp", "iat", "sub", "type"]},
    )


def new_opaque_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# --- TOTP (RFC 6238): Google/Microsoft Authenticator bilan mos

TOTP_STEP_SECONDS = 30


def new_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode()


def totp_code(secret: str, step: int) -> str:
    digest = hmac.new(base64.b32decode(secret), struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{number % 1_000_000:06d}"


def match_totp(secret: str, code: str, last_step: int | None = None) -> int | None:
    """Mos kelgan vaqt qadamini qaytaradi. Ishlatilgan kod (last_step) qayta qabul qilinmaydi."""
    now = int(time.time()) // TOTP_STEP_SECONDS
    for step in (now, now - 1, now + 1):
        if hmac.compare_digest(totp_code(secret, step), code.strip()) and (last_step is None or step > last_step):
            return step
    return None


def totp_uri(secret: str, account: str) -> str:
    query = urlencode({"secret": secret, "issuer": "XIU KPI"})
    return f"otpauth://totp/{quote('XIU KPI:' + account)}?{query}"


def _fernet() -> Fernet:
    key = hashlib.sha256(b"totp-encryption:" + settings.jwt_secret.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def encrypt_secret(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt_secret(value: str) -> str:
    return _fernet().decrypt(value.encode()).decode()
