from pydantic_settings import BaseSettings
from typing import Union, Optional
import json
import logging
import os

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    # App
    APP_NAME: str = "ITSM Portal API"
    API_VERSION: str = "v1"
    DEBUG: bool = False  # Default to False for security; must be explicitly enabled

    # Database
    # No default - must be provided via environment
    DATABASE_URL: str = None  # type: ignore

    # Redis
    REDIS_URL: str = "redis://redis:6379/0"

    # Elasticsearch
    ELASTICSEARCH_URL: str = "http://elasticsearch:9200"

    # MongoDB
    MONGODB_URL: str = "mongodb://mongodb:27017"
    MONGODB_DB: str = "itsm_logs"

    # Kafka
    KAFKA_BOOTSTRAP_SERVERS: str = "kafka:9092"

    # Security
    # No default - MUST be provided via environment
    SECRET_KEY: str = None  # type: ignore
    ALGORITHM: str = "HS256"
    # 8h default — long enough for a workday, short enough to be safe.
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    # JWT audience + issuer claims (MED-AUTH-1) — used to bind tokens to this app
    # and reject tokens minted elsewhere. MUST match what the frontend expects.
    JWT_AUDIENCE: str = "portal-web"
    JWT_ISSUER: str = "portal-web-backend"
    # Trusted reverse-proxy IPs (MED-API-3). X-Forwarded-For / X-Real-IP are only
    # honored when the DIRECT peer is one of these; otherwise the rate limiter
    # uses request.client.host so a client cannot spoof its own IP to bypass limits.
    # Default empty = don't trust forwarded headers.
    TRUSTED_PROXIES: list = []
    MAX_UPLOAD_SIZE: int = 10 * 1024 * 1024  # 10MB per file (MED-API-10)

    # Admin authentication
    # Optional - if not set, admin-login endpoint returns 503
    ADMIN_USERNAME: str = ""
    ADMIN_PASSWORD: str = ""

    # Azure AD / Entra ID
    AZURE_TENANT_ID: str = ""
    AZURE_CLIENT_ID: str = ""
    AZURE_CLIENT_SECRET: str = ""

    # CORS - Accept both list and string (for env vars)
    CORS_ORIGINS: Union[list, str] = [
        "http://localhost",
        "http://localhost:80",
        "http://localhost:3000",
        "http://localhost:5173"
    ]

    # Frontend URL for email links
    FRONTEND_URL: str = "http://localhost"

    # ── Tertiary (vendor) standalone app configuration ──────────────────────
    # URL of the separate tertiary application ({{INTEGRATION_APP_URL}})
    INTEGRATION_APP_URL: str = ""
    # API token that the tertiary app uses to authenticate against this backend
    # (generated via /api/terti-config/generate-token admin endpoint)
    INTEGRATION_API_TOKEN: str = ""
    # Secret key used by the tertiary app to sign its own vendor JWTs and verify
    # sync tokens. MUST match the INTEGRATION_SECRET_KEY in {{INTEGRATION_APP_DIR}}/.env.
    # Generate with: openssl rand -hex 32
    INTEGRATION_SECRET_KEY: str = ""

    # Sentry Error Tracking & Performance Monitoring
    SENTRY_DSN: str = ""
    SENTRY_ENVIRONMENT: str = "development"
    SENTRY_TRACES_SAMPLE_RATE: float = 0.1
    SENTRY_PROFILES_SAMPLE_RATE: float = 0.1

    # Modul 1 (exemplu) - Fernet key used to encrypt license_key at rest.
    # No default — MUST be provided via environment. validate_settings()
    # fails fast if it is missing, set to the known public placeholder, or
    # not a valid Fernet key.
    MODULE_1_LICENSE_KEY_SECRET: Optional[str] = None

    class Config:
        env_file = ".env"
        case_sensitive = True

    def get_cors_origins(self) -> list:
        """Parse CORS_ORIGINS if it's a string (from env var)"""
        if isinstance(self.CORS_ORIGINS, str):
            try:
                return json.loads(self.CORS_ORIGINS)
            except json.JSONDecodeError:
                # If not valid JSON, split by comma
                return [origin.strip() for origin in self.CORS_ORIGINS.split(',')]
        return self.CORS_ORIGINS


def validate_settings() -> Settings:
    """Validate that required settings are properly configured"""
    settings = Settings()

    # Check SECRET_KEY
    if not settings.SECRET_KEY:
        raise ValueError(
            "SECRET_KEY environment variable is required. "
            "Generate one with: openssl rand -hex 32"
        )

    if len(settings.SECRET_KEY) < 32:
        raise ValueError(
            "SECRET_KEY must be at least 32 characters long for security. "
            f"Current length: {len(settings.SECRET_KEY)}"
        )

    # ── Reject well-known dev/placeholder SECRET_KEY values ───────────────────
    # Hard-fail rather than ship a guessable JWT signing key to production.
    _FORBIDDEN_SECRETS = {
        "your-secret-key-change-in-production-minimum-32-characters",
        "dev-secret-key-change-in-production-minimum-32-chars",
        "changeme",
        "secret",
        "supersecret",
        "test",
        "test-secret-key-for-testing-only-minimum-32-characters-long!",
    }
    if settings.SECRET_KEY.lower() in {s.lower() for s in _FORBIDDEN_SECRETS}:
        raise ValueError(
            "SECRET_KEY is set to a known placeholder/dev value. "
            "Generate a fresh one with: openssl rand -hex 32"
        )

    # Reject low-entropy / repeating SECRET_KEYs (e.g. 32 x 'a').
    if len(set(settings.SECRET_KEY)) < 8:
        raise ValueError(
            "SECRET_KEY has too little entropy (fewer than 8 unique characters). "
            "Generate a fresh one with: openssl rand -hex 32"
        )

    # ── MODULE_1_LICENSE_KEY_SECRET (Fernet) validation ───────────────────────
    # Fail fast rather than silently encrypting license keys with a public or
    # missing key. Without this, every stored license_key is decryptable with
    # the well-known placeholder.
    if not settings.MODULE_1_LICENSE_KEY_SECRET:
        raise ValueError(
            "MODULE_1_LICENSE_KEY_SECRET environment variable is required. "
            'Generate one with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"'
        )

    # Reject the known public placeholder
    if settings.MODULE_1_LICENSE_KEY_SECRET == "ZmRldnJ1bnRpbWVfc2VjcmV0X2tleV9jaGFuZ2VfbWU=":
        raise ValueError(
            "MODULE_1_LICENSE_KEY_SECRET is set to the known public placeholder. "
            'Generate a fresh one with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"'
        )

    # Validate that it's a valid Fernet key (44-char base64)
    try:
        from cryptography.fernet import Fernet as _Fernet
        _Fernet(settings.MODULE_1_LICENSE_KEY_SECRET.encode())
    except Exception as exc:
        raise ValueError(
            "MODULE_1_LICENSE_KEY_SECRET is not a valid Fernet key (must be 44-char base64). "
            'Generate one with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"'
        ) from exc

    # Check DATABASE_URL
    if not settings.DATABASE_URL:
        raise ValueError(
            "DATABASE_URL environment variable is required. "
            "Example: postgresql+asyncpg://user:password@host:5432/database"
        )

    # Refuse to ship with a default DB password in production.
    if "itsm_password" in settings.DATABASE_URL or "password123" in settings.DATABASE_URL:
        # NOTE: do NOT add `import os` here — `os` is imported at module
        # level (top of file), and Python treats any `import os` inside
        # the function as a local binding that must run before any
        # `os.environ.get` reference. The local import was harmless when
        # it was the only `os` import in the file, but with the
        # module-level one it makes every prior `os.environ.get` call
        # below fail with "cannot access local variable 'os' where it
        # is not associated with a value".
        is_production = (
            os.environ.get("ENVIRONMENT", "").lower() in ("production", "prod")
            or os.environ.get("NODE_ENV", "").lower() == "production"
            or os.environ.get("DEPLOY_ENV", "").lower() in ("production", "prod")
        )
        if is_production:
            raise RuntimeError(
                "FATAL: DATABASE_URL contains a default/weak password "
                "('itsm_password' or 'password123') in a production environment. "
                "Set a strong POSTGRES_PASSWORD and rebuild."
            )
        else:
            logger.warning(
                "SECURITY WARNING: DATABASE_URL contains a default/weak password. "
                "Set a strong POSTGRES_PASSWORD before deploying to production."
            )

    # ── Production environment detection (used by guards below) ───────────
    # Set BEFORE the DEBUG/BYPASS guards so both can read it.
    is_production = (
        os.environ.get('ENVIRONMENT', '').lower() in ('production', 'prod') or
        os.environ.get('NODE_ENV', '').lower() == 'production' or
        os.environ.get('DEPLOY_ENV', '').lower() in ('production', 'prod')
    )

    # Warn if DEBUG mode is enabled
    if settings.DEBUG:
        logger.warning(
            "SECURITY WARNING: DEBUG mode is enabled. "
            "Azure AD token signature verification may be bypassed. "
            "This should NEVER be used in production!"
        )
        # Safety check: block DEBUG mode if common production indicators are present
        if is_production:
            raise RuntimeError(
                "FATAL: DEBUG mode is enabled in a production environment! "
                "Set DEBUG=false in your .env file immediately."
            )

    # ── AZURE_TOKEN_BYPASS production guard ─────────────────────────────────
    # Same enforcement level as DEBUG above. Reading directly from
    # os.environ (NOT pydantic) because auth_service.py reads it the same
    # way and we want this guard to fire even if Pydantic has not
    # validated the field yet.
    bypass_env = os.environ.get("AZURE_TOKEN_BYPASS", "").lower() in ("1", "true", "yes")
    if bypass_env:
        logger.warning(
            "SECURITY WARNING: AZURE_TOKEN_BYPASS is enabled. "
            "Azure AD token signature verification is DISABLED. "
            "Anyone with the endpoint URL can mint a JWT for admin@itsm.local "
            "and get full account takeover. This must NEVER be used in production!"
        )
        if is_production:
            raise RuntimeError(
                "FATAL: AZURE_TOKEN_BYPASS=true in a production environment. "
                "Set AZURE_TOKEN_BYPASS=false in your .env file immediately."
            )

    # Warn about admin credentials
    if not settings.ADMIN_PASSWORD:
        logger.warning(
            "ADMIN_PASSWORD is not set. "
            "The admin-login endpoint will return 503 Service Unavailable. "
            "Set ADMIN_PASSWORD in environment to enable admin login."
        )
    else:
        # Log warning if using potentially weak password
        if len(settings.ADMIN_PASSWORD) < 16:
            logger.warning(
                "ADMIN_PASSWORD is shorter than 16 characters. "
                "Consider using a stronger password."
            )

    return settings


# Create settings instance with validation
try:
    settings = validate_settings()
except Exception as e:
    logger.error(f"Configuration validation failed: {e}")
    # Create a minimal settings object for import purposes
    # This will fail at runtime when actually used
    settings = Settings()  # type: ignore
    logger.error(
        f"Application may fail to start due to missing configuration: {e}"
    )