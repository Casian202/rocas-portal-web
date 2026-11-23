from datetime import datetime, date
from typing import Optional, List, Any
from sqlalchemy import String, Integer, DateTime, Date, Boolean, Enum, ForeignKey, Text, JSON, UniqueConstraint, UUID, Numeric, BigInteger, Index, text, func, CheckConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base
import enum
import uuid

# Enums
# CLASE GENERIC pastrate din models.py sursa; restul (business) = templates/_reference/models.APPLICATION-REFERENCE.py
# CLASE EXCLUSE: 96 de clase business — inventarul complet în templates/_reference/models.APPLICATION-REFERENCE.py; înlocuiește-le la generare cu entitățile proprii ale proiectului.

class RetentionTrackable:
    """Mixin generic de retenție GDPR (pattern din datory; docs/gdpr-retention-policy)."""
    retention_expired: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    retention_expired_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

class User(RetentionTrackable, Base):
    __tablename__ = "users"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    email: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String, nullable=False)
    department: Mapped[Optional[str]] = mapped_column(String)
    job_title: Mapped[Optional[str]] = mapped_column(String, nullable=True)  # Job title from Entra ID
    role: Mapped[str] = mapped_column(String, default="user")  # user, agent, admin
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Password hash for local authentication (optional when using Azure AD)
    password_hash: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    
    # VIP status for requesters
    vip_status: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # Super-Admin flag - doar contul Digitalizare si cei logati cu admin token
    is_super_admin: Mapped[bool] = mapped_column(Boolean, default=False)

    # {{MODULE_MANAGER_ROLE}} — ex. cheie in profil pentru manager de modul
    gdpr_accepted: Mapped[bool] = mapped_column(Boolean, default=False)
    gdpr_accepted_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    # Version of the GDPR text (backend/data/portal_settings.json -> pages.GDPR.version)
    # the user accepted. Used to re-prompt when the admin edits the GDPR text.
    gdpr_accepted_version: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, default=None)
    # Self-service account deletion request (Art. 17) - internal tool: deactivates
    # immediately, a super-admin finalizes the hard delete after review.
    deletion_requested_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # Agent-specific fields
    skill_set: Mapped[Optional[List]] = mapped_column(JSON, default=list)
    current_load: Mapped[int] = mapped_column(Integer, default=0)
    
    # Relationships


# Persistent key/value settings (Postgres-backed). Used for durable runtime
# configuration that must survive a Postgres-only backup/restore (i.e. not
# stored in backend/data/portal_settings.json which lives outside the DB
# volume). The GDPR text version lives here so it does not get lost on
# restore - otherwise every user would be re-prompted to re-accept the
# GDPR text after a database restore.

class SLA(Base):
    __tablename__ = "slas"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String, nullable=False)
    priority: Mapped[str] = mapped_column(String, nullable=True)  # {{SLA_PRIORITY_ENUM}}
    response_time: Mapped[int] = mapped_column(Integer)  # minutes
    resolution_time: Mapped[int] = mapped_column(Integer)  # minutes
    
    # Relationships


class Notification(RetentionTrackable, Base):
    __tablename__ = "notifications"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    type: Mapped[str] = mapped_column(String, default="info")  # info, warning, error, success
    read: Mapped[bool] = mapped_column(Boolean, default=False)
    ticket_id: Mapped[Optional[str]] = mapped_column(String)
    form_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    application_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# Category Model

class Application(Base):
    __tablename__ = "applications"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    icon: Mapped[Optional[str]] = mapped_column(String, default="Box")
    image_url: Mapped[Optional[str]] = mapped_column(String)
    gradient: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String)
    allowed_roles: Mapped[Optional[List]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String, default="active")  # active, maintenance, deprecated
    app_url: Mapped[Optional[str]] = mapped_column(String, nullable=True)  # Link extern catre aplicatie
    video_tutorials: Mapped[Optional[List]] = mapped_column(JSON, default=list)  # [{title, url, duration}]
    documents: Mapped[Optional[List]] = mapped_column(JSON, default=list)  # [{title, url, type}]
    visibility: Mapped[str] = mapped_column(String, default="all")  # "all" = toti utilizatorii, "selected" = doar utilizatorii selectati
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# Application Agent Model - agenti responsabili pentru aplicatii

class TwoFactorCode(Base):
    """Store 2FA codes for admin authentication"""
    __tablename__ = "two_factor_codes"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_email: Mapped[str] = mapped_column(String, nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(6), nullable=False)  # 6-digit code
    method: Mapped[str] = mapped_column(String(20), default="email")  # email, totp
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # Usually 10 minutes
    used: Mapped[bool] = mapped_column(Boolean, default=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0)  # Track failed attempts
    ip_address: Mapped[Optional[str]] = mapped_column(String, nullable=True)  # IP that requested the code
    session_token: Mapped[Optional[str]] = mapped_column(String, nullable=True)  # Temporary session token for 2FA flow


# Video Progress - tracking progres video tutorial

class ApplicationUserAccess(Base):
    __tablename__ = "application_user_access"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    application_id: Mapped[str] = mapped_column(String, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    granted_by: Mapped[Optional[str]] = mapped_column(String, nullable=True)  # email admin care a acordat acces
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    application: Mapped["Application"] = relationship("Application", backref="user_access_list")
    user: Mapped["User"] = relationship("User", backref="app_access_list")


# Public Video Share - linkuri publice pentru video-uri din aplicatii

class AISettings(Base):
    """Global AI assistant settings"""
    __tablename__ = "ai_settings"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    feature_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    auto_ticket_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # AI API configuration
    ai_provider: Mapped[str] = mapped_column(String, default="ollama")  # ollama, openai
    ai_connection_type: Mapped[str] = mapped_column(String, default="ollama")  # ollama, openai_compatible
    ai_api_url: Mapped[str] = mapped_column(String, default="http://localhost:11434")
    ai_model: Mapped[str] = mapped_column(String, default="")
    ai_auth_type: Mapped[str] = mapped_column(String, default="none")  # none, bearer
    ai_api_key: Mapped[Optional[str]] = mapped_column(String, nullable=True)  # bearer token
    ai_temperature: Mapped[Optional[float]] = mapped_column(Integer, default=7)  # stored as int*10, e.g. 7 = 0.7
    ai_max_tokens: Mapped[int] = mapped_column(Integer, default=2048)
    
    system_prompt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # Daily message quota limits (configurable by super-admin)
    quota_limit_user: Mapped[int] = mapped_column(Integer, default=30)  # daily limit for user/agent roles
    quota_limit_admin: Mapped[int] = mapped_column(Integer, default=80)  # daily limit for admin/super-admin roles
    quota_extension_amount: Mapped[int] = mapped_column(Integer, default=10)  # extra messages per extension
    
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    updated_by_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)



class AIApplicationConfig(Base):
    """Per-application AI configuration (modules, documents context)"""
    __tablename__ = "ai_application_configs"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    application_id: Mapped[str] = mapped_column(String, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    modules: Mapped[Optional[List]] = mapped_column(JSON, default=list)  # ["Module A", "Module B"]
    selected_documents: Mapped[Optional[List]] = mapped_column(JSON, default=list)  # document URLs from app
    custom_context: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # extra context for AI
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    application: Mapped["Application"] = relationship("Application", backref="ai_config")



class AIChatSession(RetentionTrackable, Base):
    """Track AI chat sessions"""
    __tablename__ = "ai_chat_sessions"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    user_email: Mapped[str] = mapped_column(String, nullable=False)
    session_type: Mapped[str] = mapped_column(String, default="general")  # general, app_question, ticket_help, free_chat
    application_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    ticket_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)  # if AI created a ticket
    messages: Mapped[Optional[List]] = mapped_column(JSON, default=list)  # [{role, content, timestamp}]
    status: Mapped[str] = mapped_column(String, default="active")  # active, closed
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)



class AIMessageQuota(Base):
    """Track daily AI message quotas per user"""
    __tablename__ = "ai_message_quotas"
    __table_args__ = (
        UniqueConstraint('user_id', 'quota_date', name='uq_user_quota_date'),
    )
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    user_email: Mapped[str] = mapped_column(String, nullable=False)
    quota_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)  # date only (no time)
    messages_used: Mapped[int] = mapped_column(Integer, default=0)
    base_limit: Mapped[int] = mapped_column(Integer, default=30)  # 30 for user/agent, 80 for admin/super-admin
    extended: Mapped[bool] = mapped_column(Boolean, default=False)  # whether +10 extension was used today
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# =====================================================
# VENDOR / THIRD-PARTY COLLABORATION MODELS
# =====================================================


class Theme(Base):
    """Portal theme definition (light, dark, custom). Stores CSS vars + Tailwind overrides as JSON."""
    __tablename__ = "themes"

    # NOTE: id is UUID in PostgreSQL (matches migration add_themes_table.sql)
    # We use UUID(as_uuid=True) so SQLAlchemy binds UUID params correctly
    # and avoids `operator does not exist: uuid = character varying` errors.
    id: Mapped[Any] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    slug: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_dark: Mapped[bool] = mapped_column(Boolean, default=False)
    colors: Mapped[dict] = mapped_column(JSON, default=dict)
    created_by: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    parent_theme_id: Mapped[Optional[Any]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("themes.id", ondelete="SET NULL"), nullable=True
    )


# as plain strings and avoids "operator does not exist: uuid = character
# varying" errors (same rationale as the Theme model above).


