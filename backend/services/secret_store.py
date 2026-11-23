"""Generic encrypted key-value store backed by Postgres + Fernet.

Stores secrets (e.g. SMTP credentials) encrypted at rest using the
MODULE_1_LICENSE_KEY_SECRET Fernet key. Values are never stored in plaintext.
"""
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
import logging

from config import settings

logger = logging.getLogger(__name__)

# LAZY-INIT: we do NOT run validate_settings() at import time — that would
# break testing (tests run without env vars set). Instead, Fernet is
# initialized lazily on first use.
_fernet_instance: Optional[Fernet] = None


def _get_fernet() -> Fernet:
    """Lazy-initialize Fernet with validation."""
    global _fernet_instance
    if _fernet_instance is None:
        # settings.MODULE_1_LICENSE_KEY_SECRET is validated at startup by
        # validate_settings() (see config.py). But if someone imports
        # secret_store without running validate_settings(), do a local check.
        key = settings.MODULE_1_LICENSE_KEY_SECRET
        if not key:
            raise RuntimeError(
                "MODULE_1_LICENSE_KEY_SECRET not configured. "
                "Set it in .env or run validate_settings() at startup."
            )
        try:
            _fernet_instance = Fernet(key.encode())
        except Exception as e:
            raise RuntimeError(f"Invalid MODULE_1_LICENSE_KEY_SECRET: {e}")
    return _fernet_instance


async def get_secret(db: AsyncSession, key: str) -> Optional[str]:
    """Retrieve and decrypt a secret by key."""
    try:
        result = await db.execute(
            text("SELECT encrypted_value FROM secrets_store WHERE key = :k"),
            {"k": key}
        )
        row = result.first()
        if not row:
            return None
        decrypted = _get_fernet().decrypt(bytes(row[0]))
        return decrypted.decode()
    except InvalidToken:
        logger.error(f"Failed to decrypt '{key}' — Fernet key may have rotated")
        return None
    except Exception as e:
        logger.error(f"Error retrieving secret '{key}': {e}")
        return None


async def set_secret(db: AsyncSession, key: str, value: str) -> None:
    """Encrypt and store a secret."""
    encrypted = _get_fernet().encrypt(value.encode())
    await db.execute(
        text("""
            INSERT INTO secrets_store (key, encrypted_value, created_at, updated_at)
            VALUES (:k, :v, NOW(), NOW())
            ON CONFLICT (key) DO UPDATE
            SET encrypted_value = :v, updated_at = NOW()
        """),
        {"k": key, "v": encrypted}
    )
    await db.commit()


async def delete_secret(db: AsyncSession, key: str) -> None:
    """Delete a secret."""
    await db.execute(
        text("DELETE FROM secrets_store WHERE key = :k"),
        {"k": key}
    )
    await db.commit()
