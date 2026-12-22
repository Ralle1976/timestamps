"""
TimeStamps Backend - Configuration
Zentralisierte Konfiguration via Pydantic Settings
"""
from decimal import Decimal
from pathlib import Path

from pydantic_settings import BaseSettings
from typing import List, Optional
from functools import lru_cache


class Settings(BaseSettings):
    """Application Settings"""

    # =============================================================================
    # GENERAL
    # =============================================================================
    PROJECT_NAME: str = "TimeStamps API"
    VERSION: str = "1.5.0"
    ENVIRONMENT: str = "development"  # development, staging, production
    API_V1_PREFIX: str = "/api/v1"

    # =============================================================================
    # SECURITY
    # =============================================================================
    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    # Issuer claim for self-issued tokens; verification accepts legacy
    # issuers ("timestamps") and tokens without iss (legacy), rejecting foreign issuers.
    JWT_ISSUER: str = "timestamps"
    # Dedicated admin login separation: admins authenticate via /admin/login
    # + /api/v1/auth/admin/login rather than the employee /login portal.
    ADMIN_LOGIN_SEPARATE: bool = True
    ADMIN_LOGIN_PATH: str = "/admin/login"

    # =============================================================================
    # DATABASE (self-hosted PostgreSQL 16 + SQLAlchemy asyncpg)
    # =============================================================================
    DATABASE_URL: str
    # Binds the request's tenant to every transaction get_db opens (#282).
    # It only isolates anything with a NOBYPASSRLS database role; the
    # production role keeps BYPASSRLS until the RLS switch-over (ADR-001
    # addendum), so this stays off there.
    DB_RLS_TENANT_BINDING: bool = False

    # =============================================================================
    # CORS
    # =============================================================================
    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
    ]

    # =============================================================================
    # RATE LIMITING & REDIS
    # =============================================================================
    RATE_LIMIT_PER_MINUTE: int = 100
    REDIS_URL: Optional[str] = None
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: Optional[str] = None

    # =============================================================================
    # EMAIL (für Antrags-Benachrichtigungen)
    # =============================================================================
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    EMAIL_FROM: str = "TimeStamps <noreply@example.com>"
    # Key (Fernet, urlsafe base64 of 32 bytes) for secrets from the settings
    # page (the tenant's SMTP password). Lives in data/deploy.env and never
    # leaves the server. Without a key the API accepts no password - plain
    # text in the database is not an option.
    SETTINGS_ENCRYPTION_KEY: Optional[str] = None
    # Allows private/internal mail servers and unencrypted delivery - only
    # for an own network with a relay in it. Left off in multi-tenant
    # operation: otherwise a tenant admin could make the backend talk to
    # internal services (db, redis) or sniff a password sent in plain text.
    SMTP_ALLOW_PRIVATE_HOSTS: bool = False

    # Self-Service Passwort-Reset (S7): Link-Ziel der Reset-Mail und
    # TTL des Reset-Tokens (JWT, type="password_reset").
    FRONTEND_URL: str = "http://localhost:5173"
    RESET_PASSWORD_PATH: str = "/passwort-reset"
    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES: int = 60

    # =============================================================================
    # LOGGING & MONITORING
    # =============================================================================
    LOG_LEVEL: str = "INFO"
    SENTRY_DSN: Optional[str] = None

    # =============================================================================
    # FEATURE FLAGS
    # =============================================================================
    DEMO_MODE: bool = False
    DEMO_DEFAULT_TENANT_SLUG: str = "mustermann-bau"
    DEMO_AUTO_SANDBOX_ON_LOGIN: bool = True
    ENABLE_OFFLINE_MODE: bool = True
    ENABLE_CSV_EXPORT: bool = True
    ENABLE_ANALYTICS: bool = False
    # Web-Push VAPID keys (§12.1) live strictly in server .env / env vars (never in Git).
    VAPID_PUBLIC_KEY: Optional[str] = None
    VAPID_PRIVATE_KEY: Optional[str] = None
    VAPID_SUBJECT: str = "mailto:admin@example.com"

    # =============================================================================
    # EXPORT & ARCHIVIERUNG (GoBD: 10 Jahre Aufbewahrung, DSGVO Art. 32)
    # =============================================================================
    # Persistentes Verzeichnis fuer Personendaten-Exporte. Niemals /tmp:
    # dort sind Dateien zwischen Benutzern sichtbar und fluechtig.
    EXPORT_DIR: str = str(Path(__file__).resolve().parents[2] / "var" / "exports")

    # =============================================================================
    # TENANT DEFAULTS
    # =============================================================================
    DEFAULT_RUNDUNG: str = "5_min"
    DEFAULT_AUTO_AUSSTEMPELUNG: bool = False
    # MiLoG-Fallback für Mandanten ohne tenant_settings.mindestlohn_eur.
    # Recherche-Wert 2026 (BMAS: 13,90 EUR ab 01.01.2026, 14,60 EUR ab 2027)
    # als Orientierung — KEINE Gesetzeswahrheit: Stand bitte prüfen und
    # jährlich anpassen (Umgebungsvariable DEFAULT_MINDESTLOHN_EUR).
    DEFAULT_MINDESTLOHN_EUR: Decimal = Decimal("13.90")
    # BMF-Auslandspauschalen (Wave 10B): optionale JSON-Quelle fuer den Abruf
    # unter Einstellungen -> BMF-Pauschalen. Nur serverseitig gesetzt und nie
    # vom Client uebergebbar (kein SSRF). Ohne Angabe bleibt der JSON-Import.
    BMF_PAUSCHALEN_QUELLE_URL: Optional[str] = None

    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()


# Singleton Settings Instance
settings = get_settings()
