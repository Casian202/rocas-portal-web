"""GDPR audit logging service (Art. 30 - records of processing activities).

Persists GDPR-relevant events (consent given, consent re-required, data
export, deletion requests, etc.) to MongoDB so there is a durable trail of
who did what and when. This is intentionally decoupled from PostgreSQL:
MongoDB was already provisioned for audit logs (see docker-compose.yml /
CLAUDE.md) but was previously unused (`worker.log_to_mongodb` was defined
but never called).

Design goals:
- Never raise / never block the calling request. Audit logging is
  best-effort: if MongoDB is unreachable, we log a warning and move on.
- Single shared Motor client (async MongoDB driver), lazily created.
"""
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from motor.motor_asyncio import AsyncIOMotorClient

from config import settings

logger = logging.getLogger(__name__)

AUDIT_COLLECTION_NAME = "gdpr_audit_log"

# Recognized event types (informational - not enforced, keeps things discoverable)
EVENT_GDPR_ACCEPTED = "gdpr_accepted"
EVENT_GDPR_RECONSENT_REQUIRED = "gdpr_reconsent_required"
EVENT_DATA_EXPORT = "data_export"
EVENT_ACCOUNT_DELETION_REQUESTED = "account_deletion_requested"
EVENT_ACCOUNT_DELETION_CANCELLED = "account_deletion_cancelled"
EVENT_RETENTION_MARKED = "retention_marked"
EVENT_RETENTION_PURGED = "retention_purged"

_client: Optional[AsyncIOMotorClient] = None


def get_mongo_client() -> AsyncIOMotorClient:
    """Lazily create the shared Motor client (one per process)."""
    global _client
    if _client is None:
        _client = AsyncIOMotorClient(
            settings.MONGODB_URL,
            serverSelectionTimeoutMS=3000,
        )
    return _client


def get_audit_collection():
    client = get_mongo_client()
    db = client[settings.MONGODB_DB]
    return db[AUDIT_COLLECTION_NAME]


# Art. 30(5) GDPR: audit logs retained for 10 years maximum.
# MongoDB TTL index drops documents automatically after this period.
# Index is created idempotently on first access (or by ensure_retention_ttl).
AUDIT_RETENTION_YEARS = 10
AUDIT_RETENTION_SECONDS = AUDIT_RETENTION_YEARS * 365 * 24 * 3600
_TTL_INDEX_NAME = "timestamp_ttl_10y"


async def ensure_retention_ttl() -> bool:
    """Idempotently create the TTL index on gdpr_audit_log.timestamp.

    Returns True if the index was created (or already existed), False on
    Mongo failure (audit logging must never block the calling request, so
    TTL setup is best-effort too).
    """
    try:
        collection = get_audit_collection()
        # create_index is idempotent: if the index exists with the same
        # spec, it's a no-op. If it exists with a different spec, Mongo
        # raises - we catch that and continue.
        await collection.create_index(
            "timestamp",
            expireAfterSeconds=AUDIT_RETENTION_SECONDS,
            name=_TTL_INDEX_NAME,
        )
        return True
    except Exception as exc:
        # Different TTL already set, or Mongo unreachable - log and move on.
        logger.warning("[AuditService] Failed to ensure TTL index: %s", exc)
        return False


class AuditService:
    """Static-method facade for logging/reading GDPR audit events."""

    @staticmethod
    async def log_event(
        event_type: str,
        user_email: str,
        details: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        actor_email: Optional[str] = None,
    ) -> bool:
        """Log a GDPR-relevant event to MongoDB.

        Returns True if the event was persisted, False otherwise (never
        raises - audit logging must not break the primary request flow).
        Lazily ensures the 10-year TTL index exists on first call.
        """
        try:
            collection = get_audit_collection()
            doc = {
                "event_type": event_type,
                "user_email": user_email,
                "actor_email": actor_email or user_email,
                "details": details or {},
                "ip_address": ip_address,
                "timestamp": datetime.now(timezone.utc),
            }
            await collection.insert_one(doc)
            # Best-effort: set up the 10-year TTL index once.
            await ensure_retention_ttl()
            return True
        except Exception as exc:
            logger.warning(
                "[AuditService] Failed to log event '%s' for %s: %s",
                event_type, user_email, exc,
            )
            return False

    @staticmethod
    async def get_user_audit_trail(user_email: str, limit: int = 200) -> List[Dict[str, Any]]:
        """Fetch the audit trail for a single user, most recent first."""
        try:
            collection = get_audit_collection()
            cursor = collection.find({"user_email": user_email}).sort("timestamp", -1).limit(limit)
            events = await cursor.to_list(length=limit)
            for event in events:
                event["_id"] = str(event["_id"])
                if isinstance(event.get("timestamp"), datetime):
                    event["timestamp"] = event["timestamp"].isoformat()
            return events
        except Exception as exc:
            logger.warning(
                "[AuditService] Failed to fetch audit trail for %s: %s",
                user_email, exc,
            )
            return []
