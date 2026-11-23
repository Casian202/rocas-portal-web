"""GDPR retention checker (Art. 5(1)(e)).

Marks rows as expired based on the retention policy in
docs/gdpr-retention-policy.md. Actual DELETE happens only after admin
confirmation via /api/admin/retention/* (Opțiunea C - hibrid: march on
schedule, delete on demand).

Design:
- Single entry point: `mark_expired_rows()` for the periodic Celery task
- One source of truth: `RETENTION_RULES` dict, keyed by table name
- Idempotent: running twice in the same day is safe (it only sets
  retention_expired=True on rows that are not yet flagged AND whose
  computed expiry has passed)
- Never raises: logs warnings instead of breaking the Celery task
"""
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from models import (
    AIChatSession,
    Comment,
    DocumentProgress,
    Notification,
    Ticket,
    User,
    UserLoginActivity,
    VideoProgress,
)

logger = logging.getLogger(__name__)


# Retention rules per table. `date_column` is the column whose age
# determines expiry; `retention_days` matches the policy in
# docs/gdpr-retention-policy.md (max values per Romanian labor law /
# accounting law / legitimate-interest analysis).
RETENTION_RULES: Dict[str, Dict[str, Any]] = {
    "users": {
        "model": User,
        "date_column": "created_date",
        # 50 years post-employment per Codul Muncii. We use account
        # creation date as a conservative proxy (the actual trigger is
        # contract termination, which is not modelled on User yet).
        "retention_days": 50 * 365,
    },
    "tickets": {
        "model": Ticket,
        "date_column": "created_date",
        "retention_days": 10 * 365,
    },
    "comments": {
        "model": Comment,
        "date_column": "created_date",
        "retention_days": 10 * 365,
    },
    "user_login_activities": {
        "model": UserLoginActivity,
        "date_column": "login_date",
        "retention_days": 90,
    },
    "ai_chat_sessions": {
        "model": AIChatSession,
        "date_column": "created_date",
        "retention_days": 365,  # 12 months - upper bound of policy
    },
    "video_progress": {
        "model": VideoProgress,
        "date_column": "started_date",
        "retention_days": 2 * 365,
    },
    "document_progress": {
        "model": DocumentProgress,
        "date_column": "started_date",
        "retention_days": 5 * 365,
    },
    "notifications": {
        "model": Notification,
        "date_column": "created_date",
        "retention_days": 90,
    },
}


class RetentionService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def mark_expired_rows(self, as_of: datetime = None) -> Dict[str, int]:
        """Mark rows whose retention period has elapsed.

        For each table in RETENTION_RULES, sets retention_expired=True and
        retention_expired_at=now() on rows where:
          - retention_expired is already False
          - date_column < (now - retention_days)

        Returns a dict of {table: marked_count}.
        """
        as_of = as_of or datetime.utcnow()
        results: Dict[str, int] = {}

        for table_name, rule in RETENTION_RULES.items():
            model = rule["model"]
            date_col = getattr(model, rule["date_column"])
            cutoff = as_of - timedelta(days=rule["retention_days"])

            try:
                stmt = (
                    update(model)
                    .where(model.retention_expired == False)  # noqa: E712
                    .where(date_col < cutoff)
                    .values(retention_expired=True, retention_expired_at=as_of)
                )
                result = await self.db.execute(stmt)
                results[table_name] = result.rowcount or 0
            except Exception as exc:
                logger.warning("[RetentionService] mark failed for %s: %s", table_name, exc)
                results[table_name] = -1

        await self.db.commit()
        return results

    async def list_expired_for_purge(self, table_name: str) -> List[Dict[str, Any]]:
        """Return the expired rows for a given table (for the admin preview
        before they confirm physical deletion).
        """
        if table_name not in RETENTION_RULES:
            return []
        model = RETENTION_RULES[table_name]["model"]
        stmt = select(model).where(model.retention_expired == True)  # noqa: E712
        result = await self.db.execute(stmt)
        rows = result.scalars().all()
        # Serialize only safe identifiers + the marked timestamp.
        out = []
        for row in rows:
            out.append({
                "id": getattr(row, "id", None),
                "retention_expired_at": getattr(row, "retention_expired_at", None),
            })
        return out

    async def count_expired(self, table_name: str) -> int:
        if table_name not in RETENTION_RULES:
            return 0
        model = RETENTION_RULES[table_name]["model"]
        stmt = select(model).where(model.retention_expired == True)  # noqa: E712
        result = await self.db.execute(stmt)
        return len(result.scalars().all())

    async def purge_table(self, table_name: str, actor_email: str) -> int:
        """Physically DELETE all rows with retention_expired=True.

        Intended to be called only after admin explicit confirmation.
        Writes an audit event afterwards.
        """
        if table_name not in RETENTION_RULES:
            return 0
        model = RETENTION_RULES[table_name]["model"]
        stmt = (
            update(model)
            .where(model.retention_expired == True)  # noqa: E712
            .values(retention_expired=False, retention_expired_at=None)
        )
        # Soft-reset before delete? No - we want real DELETE. Use raw SQL.
        from sqlalchemy import text
        result = await self.db.execute(
            text(f"DELETE FROM {table_name} WHERE retention_expired = TRUE")
        )
        await self.db.commit()
        deleted = result.rowcount or 0

        # Audit log (best-effort, never raises)
        try:
            from services.audit_service import AuditService
            await AuditService.log_event(
                event_type="retention_purged",
                user_email=actor_email,
                details={"table": table_name, "deleted_count": deleted},
            )
        except Exception as exc:
            logger.warning("[RetentionService] audit log failed: %s", exc)

        return deleted