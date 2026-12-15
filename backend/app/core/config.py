from urllib.parse import urlsplit

from pydantic_settings import BaseSettings, SettingsConfigDict

WEAK_SECRETS = {"", "changeme", "changeme-in-production", "secret", "kpi", "password"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(case_sensitive=False)

    database_url: str
    redis_url: str
    jwt_secret: str
    jwt_access_expire_minutes: int = 15
    # Refresh token umri; har yangilanganda almashadi (rotatsiya).
    jwt_refresh_expire_days: int = 7
    # Shuncha vaqt harakatsiz qolgan sessiya yopiladi.
    session_idle_minutes: int = 120
    env: str = "development"
    super_admin_email: str
    super_admin_password: str

    # Parol bilan kirish himoyasi
    login_max_attempts: int = 5
    login_lock_minutes: int = 15
    # Boshqaruv hisoblari (admin, super_admin) uchun 2 bosqichli kirish majburiymi. Bo'sh = faqat production'da.
    require_admin_2fa: bool | None = None

    # HEMIS OAuth2 (university SSO) - see docs/HEMIS_OAUTH.md
    hemis_base_url: str = "https://hemis.xiuedu.uz"
    hemis_client_id: str = ""
    hemis_client_secret: str = ""
    hemis_redirect_uri: str = ""
    frontend_base_url: str = "http://localhost:6100"

    # HEMIS REST API (server-side employee directory, separate token from OAuth
    # above - generated in the HEMIS admin panel) - see app/services/hemis_rest.py
    hemis_rest_base_url: str = "https://student.xiuedu.uz/rest"
    hemis_api_token: str = ""

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @property
    def cookie_secure(self) -> bool:
        return self.is_production

    @property
    def admin_2fa_required(self) -> bool:
        return self.is_production if self.require_admin_2fa is None else self.require_admin_2fa

    @property
    def allowed_origin(self) -> str:
        parts = urlsplit(self.frontend_base_url)
        return f"{parts.scheme}://{parts.netloc}"

    def assert_production_ready(self) -> None:
        """Zaif sir bilan production'da ishga tushishdan ko'ra to'xtagan yaxshi."""
        if not self.is_production:
            return
        problems = []
        if self.jwt_secret.lower() in WEAK_SECRETS or len(self.jwt_secret) < 32:
            problems.append("JWT_SECRET kamida 32 belgili tasodifiy qiymat bo'lishi kerak (openssl rand -hex 32)")
        if self.super_admin_password.lower() in WEAK_SECRETS or len(self.super_admin_password) < 12:
            problems.append("SUPER_ADMIN_PASSWORD kamida 12 belgili bo'lishi kerak")
        if not self.frontend_base_url.startswith("https://"):
            problems.append("FRONTEND_BASE_URL https:// bilan boshlanishi kerak")
        if problems:
            raise RuntimeError("Xavfsizlik sozlamalari to'liq emas: " + "; ".join(problems))


settings = Settings()
