"""GDPR data export service (Art. 20 - right to data portability).

Aggregates the personal data associated with a single user account into a
single JSON-serializable structure so it can be downloaded on demand.
Scoped to an internal corporate tool: pulls from the tables that store
user-identifiable content (tickets, comments, login activity, AI chat
sessions, video/document training progress).
"""
from datetime import datetime
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models import (
    AIChatSession,
    Comment,
    DocumentProgress,
    Ticket,
    User,
    UserLoginActivity,
    VideoProgress,
)


def _iso(value):
    return value.isoformat() if isinstance(value, datetime) else value


def _enum_value(value):
    return value.value if hasattr(value, "value") else value


class DataExportService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def export_user_data(self, user: User) -> Dict[str, Any]:
        return {
            "export_generated_at": datetime.utcnow().isoformat(),
            "profile": await self._export_profile(user),
            "tickets_requested": await self._export_tickets_requested(user),
            "tickets_assigned": await self._export_tickets_assigned(user),
            "comments": await self._export_comments(user),
            "login_activity": await self._export_login_activity(user),
            "ai_chat_sessions": await self._export_ai_chat_sessions(user),
            "video_progress": await self._export_video_progress(user),
            "document_progress": await self._export_document_progress(user),
        }

    async def _export_profile(self, user: User) -> Dict[str, Any]:
        return {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "department": user.department,
            "job_title": getattr(user, "job_title", None),
            "role": user.role,
            "created_date": _iso(user.created_date),
            "gdpr_accepted": user.gdpr_accepted,
            "gdpr_accepted_date": _iso(user.gdpr_accepted_date),
            "gdpr_accepted_version": getattr(user, "gdpr_accepted_version", None),
        }

    async def _export_tickets_requested(self, user: User) -> List[Dict[str, Any]]:
        result = await self.db.execute(select(Ticket).where(Ticket.requester_id == user.id))
        return [
            {
                "id": t.id,
                "title": t.title,
                "status": _enum_value(t.status),
                "priority": _enum_value(t.priority),
                "created_date": _iso(t.created_date),
            }
            for t in result.scalars().all()
        ]

    async def _export_tickets_assigned(self, user: User) -> List[Dict[str, Any]]:
        result = await self.db.execute(select(Ticket).where(Ticket.assigned_agent_id == user.id))
        return [
            {
                "id": t.id,
                "title": t.title,
                "status": _enum_value(t.status),
                "priority": _enum_value(t.priority),
                "created_date": _iso(t.created_date),
            }
            for t in result.scalars().all()
        ]

    async def _export_comments(self, user: User) -> List[Dict[str, Any]]:
        result = await self.db.execute(select(Comment).where(Comment.author_id == user.id))
        return [
            {
                "id": c.id,
                "ticket_id": c.ticket_id,
                "text": c.text,
                "created_date": _iso(c.created_date),
            }
            for c in result.scalars().all()
        ]

    async def _export_login_activity(self, user: User) -> List[Dict[str, Any]]:
        result = await self.db.execute(
            select(UserLoginActivity).where(UserLoginActivity.user_id == user.id)
        )
        return [
            {
                "login_date": _iso(a.login_date),
                "ip_address": a.ip_address,
                "user_agent": a.user_agent,
            }
            for a in result.scalars().all()
        ]

    async def _export_ai_chat_sessions(self, user: User) -> List[Dict[str, Any]]:
        result = await self.db.execute(select(AIChatSession).where(AIChatSession.user_id == user.id))
        return [
            {
                "id": s.id,
                "session_type": s.session_type,
                "messages": s.messages,
                "created_date": _iso(s.created_date),
            }
            for s in result.scalars().all()
        ]

    async def _export_video_progress(self, user: User) -> List[Dict[str, Any]]:
        result = await self.db.execute(select(VideoProgress).where(VideoProgress.user_id == user.id))
        return [
            {
                "video_title": v.video_title,
                "progress_percentage": v.progress_percentage,
                "completed": v.completed,
                "last_watched_date": _iso(v.last_watched_date),
            }
            for v in result.scalars().all()
        ]

    async def _export_document_progress(self, user: User) -> List[Dict[str, Any]]:
        result = await self.db.execute(select(DocumentProgress).where(DocumentProgress.user_id == user.id))
        return [
            {
                "document_title": d.document_title,
                "read": d.read,
                "acknowledged": d.acknowledged,
                "last_accessed_date": _iso(d.last_accessed_date),
            }
            for d in result.scalars().all()
        ]
