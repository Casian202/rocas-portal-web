"""Configurare RoCasScan Web Portal (lean).

Cerințe: R1 conturi, R5 quota, R3 upload chunked, R4 joburi demo, R7 copilot.
Valorile sensibile vin din .env (prefix ROCA_); demo-ul pornește cu SQLite.
"""
from pydantic_settings import BaseSettings
from typing import Union
import os
import logging

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    APP_NAME: str = "RoCasScan Web Portal"
    API_VERSION: str = "v1"
    DEBUG: bool = False

    # SQLite implicit (demo local); Postgres asyncpg la instalare reală
    DATABASE_URL: str = "sqlite+aiosqlite:///./data/rocas.db"

    # Securitate (opsecp: min 32 caractere, din .env)
    SECRET_KEY: str = ""
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720  # 12h sesiune demo

    # CORS / Frontend
    CORS_ORIGINS: Union[list, str] = [
        "http://localhost:5173", "http://localhost:4173",
        "http://192.168.0.228:5173", "http://192.168.0.228:4173",
    ]
    FRONTEND_URL: str = "http://localhost:5173"

    # Stocare fișiere (capture/artefacte)
    STORAGE_DIR: str = "./data/rocas_artifacts"
    QUOTA_BYTES: int = 5 * 1024 * 1024 * 1024       # D1: 5 GB / utilizator (demo)
    MAX_FILE_BYTES: int = 1 * 1024 * 1024 * 1024    # 1 GB / fișier (demo)
    UPLOAD_CHUNK_SIZE: int = 8 * 1024 * 1024        # ADR-2: 8 MB, ca tus în RoCasScan

    # Joburi (ADR-3) — pipeline demo SIMULAT, marcat explicit (job.kind)
    JOBS_DEMO: bool = True
    JOB_DEMO_TICK_SECONDS: float = 1.0

    # Copilot LLM (D5/ADR-6) — endpoint OpenAI-compat; gol = rețete demo locale
    LLM_BASE_URL: str = ""
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_TIMEOUT_SECONDS: int = 25

    # Registry device (ADR-3) — lease demo 2h (RoCasScan real: 24h)
    DEVICE_LEASE_HOURS: int = 2

    # SolidCraft (nota v0.4) — motorul parametric, configurabil la admin
    SOLIDCRAFT_URL: str = "http://solidcraft-engine:7400"
    ADMIN_EMAIL: str = ""  # e-mail-ul contului administrator al portalului

    class Config:
        env_file = ".env"
        env_prefix = "ROCA_"
        case_sensitive = True
        extra = "ignore"  # tolerăm variabile ROCA_* suplimentare (admin/ops, fără schemă)


def validate_settings() -> Settings:
    settings = Settings()
    forbidden = {"changeme", "secret", "supersecret", "test"}
    if (not settings.SECRET_KEY or len(settings.SECRET_KEY) < 32
            or settings.SECRET_KEY.lower() in forbidden):
        raise ValueError(
            "SECRET_KEY obligatoriu din .env — min 32 caractere. "
            "Generează cu: openssl rand -hex 32"
        )
    if ("sqlite" not in settings.DATABASE_URL
            and ("password123" in settings.DATABASE_URL
                 or "itsm_password" in settings.DATABASE_URL)):
        logger.warning("SECURITY WARNING: DATABASE_URL conține parolă slabă cunoscută.")
    return settings


try:
    settings = validate_settings()
except Exception as e:  # demo/QA fără .env: cheie ephemerală, marcat în log
    logger.error("Configurare lipsă .env (%s) — pornesc cu cheie ephemerală (demo-only).", e)
    settings = Settings()
    settings.SECRET_KEY = os.urandom(32).hex()  # valabil doar pentru procesul curent
