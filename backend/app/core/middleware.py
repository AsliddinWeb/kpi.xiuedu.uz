import ipaddress

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response

from app.core.config import settings
from app.core.i18n import get_locale, t
from app.services.audit import request_origin

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; sandbox",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Resource-Policy": "same-origin",
}


def client_ip(request: Request) -> str:
    """Haqiqiy mijoz IP'si. Backend faqat nginx orqali ochiq, shuning uchun nginx o'rnatgan
    X-Real-IP ishonchli; u bo'lmasa (yoki noto'g'ri bo'lsa) ulanish manzili olinadi."""
    header = request.headers.get("x-real-ip", "")
    try:
        return str(ipaddress.ip_address(header))
    except ValueError:
        return request.client.host if request.client else "unknown"


class SecurityMiddleware(BaseHTTPMiddleware):
    """CSRF (Origin tekshiruvi), xavfsizlik sarlavhalari va audit uchun so'rov manbasi."""

    async def dispatch(self, request: Request, call_next) -> Response:
        if request.method not in SAFE_METHODS:
            origin = request.headers.get("origin")
            cross_site = request.headers.get("sec-fetch-site") in ("cross-site", "same-site")
            if cross_site or (origin is not None and origin != settings.allowed_origin):
                return JSONResponse(status_code=403, content={"detail": t("bad_origin", get_locale(request))})

        token = request_origin.set((client_ip(request), (request.headers.get("user-agent") or "")[:300] or None))
        try:
            response = await call_next(request)
        finally:
            request_origin.reset(token)

        if not request.url.path.startswith(("/docs", "/redoc", "/openapi")):
            for name, value in SECURITY_HEADERS.items():
                response.headers.setdefault(name, value)
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response
