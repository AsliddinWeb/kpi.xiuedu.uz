import os

import jwt
from fastapi import Request
from slowapi import Limiter

from app.core.config import settings
from app.core.middleware import client_ip
from app.core.security import decode_token

# Redis-backed storage: production runs several uvicorn workers, so the counters
# must be shared between processes - otherwise every limit is multiplied by the
# worker count.
#
# RATE_LIMIT_ENABLED=false lets the test suite disable limiting.
_enabled = os.getenv("RATE_LIMIT_ENABLED", "true").lower() != "false"


def user_or_ip(request: Request) -> str:
    """Universitetda yuzlab xodim bitta tashqi IP ortida bo'ladi - kirgan foydalanuvchi alohida sanaladi."""
    try:
        return f"user:{decode_token(request.cookies.get('access_token') or '')['sub']}"
    except jwt.PyJWTError:
        return client_ip(request)


limiter = Limiter(key_func=client_ip, enabled=_enabled, storage_uri=settings.redis_url)
