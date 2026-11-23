from datetime import datetime, date
from typing import Optional, List, Any
from sqlalchemy import String, Integer, DateTime, Date, Boolean, Enum, ForeignKey, Text, JSON, UniqueConstraint, UUID, Numeric, BigInteger, Index, text, func, CheckConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base
import enum
import uuid

# Enums
class TicketStatus(str, enum.Enum):
    NEW = "new"
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    PENDING = "pending"
    RESOLVED = "resolved"
    CLOSED = "closed"

class TicketPriority(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class TicketType(str, enum.Enum):
    SERVICE_REQUEST = "service_request"
    INCIDENT = "incident"
    PROBLEM = "problem"
    CHANGE_REQUEST = "change_request"

class RiskLevel(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

class ApprovalStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"

class AssetStatus(str, enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    MAINTENANCE = "maintenance"
    RETIRED = "retired"


# Mixin for GDPR retention marking (Art. 5(1)(e)).
# Every table that holds time-bounded PII gets two columns:
#   retention_expired  : TRUE once the retention period has elapsed
#   retention_expired_at: timestamp of the marking (NULL = not yet marked)
#
# The retention_checker Celery task flips these flags based on the policy
# in docs/gdpr-retention-policy.md. Actual DELETE only happens after admin
# confirmation via /api/admin/retention/* endpoints (Opțiunea C - hibrid).
class RetentionTrackable:
    retention_expired: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    retention_expired_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


# Base User Model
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

    # AquaKeys Manager: can manage AquaKeys (assign licenses, see all) without admin panel access
    is_license_manager: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # GDPR acceptance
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
    requested_tickets: Mapped[List["Ticket"]] = relationship(
        "Ticket",
        foreign_keys="Ticket.requester_id",
        back_populates="requester"
    )
    assigned_tickets: Mapped[List["Ticket"]] = relationship(
        "Ticket",
        foreign_keys="Ticket.assigned_agent_id",
        back_populates="assigned_agent"
    )
    assets: Mapped[List["ConfigurationItem"]] = relationship(
        "ConfigurationItem",
        back_populates="owner"
    )


# Persistent key/value settings (Postgres-backed). Used for durable runtime
# configuration that must survive a Postgres-only backup/restore (i.e. not
# stored in backend/data/portal_settings.json which lives outside the DB
# volume). The GDPR text version lives here so it does not get lost on
# restore - otherwise every user would be re-prompted to re-accept the
# GDPR text after a database restore.
class PortalSetting(Base):
    __tablename__ = "portal_settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# SLA Model
class SLA(Base):
    __tablename__ = "slas"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String, nullable=False)
    priority: Mapped[TicketPriority] = mapped_column(Enum(TicketPriority))
    response_time: Mapped[int] = mapped_column(Integer)  # minutes
    resolution_time: Mapped[int] = mapped_column(Integer)  # minutes
    
    # Relationships
    tickets: Mapped[List["Ticket"]] = relationship("Ticket", back_populates="sla")

# Base Ticket Model (Abstract)
class Ticket(RetentionTrackable, Base):
    __tablename__ = "tickets"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    title: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[TicketStatus] = mapped_column(Enum(TicketStatus), default=TicketStatus.NEW)
    priority: Mapped[TicketPriority] = mapped_column(Enum(TicketPriority), default=TicketPriority.MEDIUM)
    ticket_type: Mapped[TicketType] = mapped_column(Enum(TicketType), nullable=False)
    
    # Requester info
    requester_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    requester_email: Mapped[str] = mapped_column(String)
    requester_name: Mapped[str] = mapped_column(String)
    requester_department: Mapped[Optional[str]] = mapped_column(String)
    
    # Assignment
    assigned_agent_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"))
    assigned_team_id: Mapped[Optional[str]] = mapped_column(String)
    
    # Claimed by - agentul care a preluat tichetul (doar el poate edita)
    claimed_by_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"))
    claimed_by_name: Mapped[Optional[str]] = mapped_column(String)
    claimed_date: Mapped[Optional[datetime]] = mapped_column(DateTime)
    
    # Application context
    application_id: Mapped[Optional[str]] = mapped_column(String)
    application_name: Mapped[Optional[str]] = mapped_column(String)
    
    # SLA
    sla_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("slas.id"))
    sla_due_date: Mapped[Optional[datetime]] = mapped_column(DateTime)
    sla_breached: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # Metadata
    attachments: Mapped[Optional[List]] = mapped_column(JSON, default=list)
    tags: Mapped[Optional[List]] = mapped_column(JSON, default=list)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    resolved_date: Mapped[Optional[datetime]] = mapped_column(DateTime)
    closed_date: Mapped[Optional[datetime]] = mapped_column(DateTime)
    
    # Type-specific fields (polymorphic)
    # For Incident
    severity: Mapped[Optional[int]] = mapped_column(Integer)
    outage_start: Mapped[Optional[datetime]] = mapped_column(DateTime)
    outage_end: Mapped[Optional[datetime]] = mapped_column(DateTime)
    
    # For Problem
    root_cause: Mapped[Optional[str]] = mapped_column(Text)
    workaround: Mapped[Optional[str]] = mapped_column(Text)
    
    # For ChangeRequest
    risk_level: Mapped[Optional[RiskLevel]] = mapped_column(Enum(RiskLevel))
    backup_plan: Mapped[Optional[str]] = mapped_column(Text)
    sched_start: Mapped[Optional[datetime]] = mapped_column(DateTime)
    
    # For ServiceRequest
    catalog_item: Mapped[Optional[str]] = mapped_column(String)
    approval_status: Mapped[Optional[ApprovalStatus]] = mapped_column(Enum(ApprovalStatus))
    
    # Resolution
    resolution_code: Mapped[Optional[str]] = mapped_column(String)
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text)
    
    # Reopen request fields
    reopen_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    reopen_request_reason: Mapped[Optional[str]] = mapped_column(Text)
    reopen_request_date: Mapped[Optional[datetime]] = mapped_column(DateTime)
    reopen_rejected: Mapped[bool] = mapped_column(Boolean, default=False)
    reopen_rejected_reason: Mapped[Optional[str]] = mapped_column(Text)
    reopen_rejected_date: Mapped[Optional[datetime]] = mapped_column(DateTime)
    
    # SLA Extension fields
    sla_original_due_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    sla_extended_by_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    sla_extended_by_name: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    sla_extension_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sla_extension_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # Transfer fields
    original_agent_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    original_agent_name: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    transfer_status: Mapped[Optional[str]] = mapped_column(String, nullable=True)  # pending, accepted, refused
    transfer_to_agent_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    transfer_to_agent_name: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    transfer_reason: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    transfer_refused_reason: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    transfer_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    transfer_decided_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # Vendor delegation flag
    sent_to_vendor: Mapped[bool] = mapped_column(Boolean, default=False)
    vendor_ticket_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    
    # Relationships
    requester: Mapped["User"] = relationship(
        "User",
        foreign_keys=[requester_id],
        back_populates="requested_tickets"
    )
    assigned_agent: Mapped[Optional["User"]] = relationship(
        "User",
        foreign_keys=[assigned_agent_id],
        back_populates="assigned_tickets"
    )
    sla: Mapped[Optional["SLA"]] = relationship("SLA", back_populates="tickets")
    comments: Mapped[List["Comment"]] = relationship("Comment", back_populates="ticket", cascade="all, delete-orphan")
    affected_assets: Mapped[List["ConfigurationItem"]] = relationship(
        "ConfigurationItem",
        secondary="ticket_assets",
        back_populates="related_tickets"
    )

# Comment Model
class Comment(RetentionTrackable, Base):
    __tablename__ = "comments"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    ticket_id: Mapped[str] = mapped_column(String, ForeignKey("tickets.id"))
    author_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    author_name: Mapped[str] = mapped_column(String)
    author_email: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    author_role: Mapped[Optional[str]] = mapped_column(String, nullable=True)  # 'admin', 'super_admin', 'agent', 'user'
    text: Mapped[str] = mapped_column(Text, nullable=False)
    is_internal: Mapped[bool] = mapped_column(Boolean, default=False)
    attachments: Mapped[Optional[List]] = mapped_column(JSON, default=list)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    ticket: Mapped["Ticket"] = relationship("Ticket", back_populates="comments")

# Configuration Item (Asset)
class ConfigurationItem(Base):
    __tablename__ = "configuration_items"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    asset_tag: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    location: Mapped[Optional[str]] = mapped_column(String)
    status: Mapped[AssetStatus] = mapped_column(Enum(AssetStatus), default=AssetStatus.ACTIVE)
    
    # Owner
    owner_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"))
    
    # Metadata
    category: Mapped[Optional[str]] = mapped_column(String)
    manufacturer: Mapped[Optional[str]] = mapped_column(String)
    model: Mapped[Optional[str]] = mapped_column(String)
    serial_number: Mapped[Optional[str]] = mapped_column(String)
    purchase_date: Mapped[Optional[datetime]] = mapped_column(DateTime)
    warranty_expiry: Mapped[Optional[datetime]] = mapped_column(DateTime)
    
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    owner: Mapped[Optional["User"]] = relationship("User", back_populates="assets")
    related_tickets: Mapped[List["Ticket"]] = relationship(
        "Ticket",
        secondary="ticket_assets",
        back_populates="affected_assets"
    )

# Association Table for Ticket-Asset relationship
from sqlalchemy import Table, Column

ticket_assets = Table(
    'ticket_assets',
    Base.metadata,
    Column('ticket_id', String, ForeignKey('tickets.id'), primary_key=True),
    Column('asset_id', String, ForeignKey('configuration_items.id'), primary_key=True)
)

# Notification Model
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
class Category(Base):
    __tablename__ = "categories"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String, nullable=False)
    value: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    label: Mapped[str] = mapped_column(String, nullable=False)
    gradient: Mapped[Optional[str]] = mapped_column(String, default="from-blue-500 to-indigo-600")
    icon: Mapped[Optional[str]] = mapped_column(String, default="Box")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# Application Model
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
class ApplicationAgent(Base):
    __tablename__ = "application_agents"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    application_id: Mapped[str] = mapped_column(String, ForeignKey("applications.id"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    created_by: Mapped[Optional[str]] = mapped_column(String)  # Super-admin care l-a creat
    
    # Relationships
    user: Mapped["User"] = relationship("User", backref="agent_applications")
    application: Mapped["Application"] = relationship("Application", backref="agents")


# User Login Activity - tracking logari utilizatori
class UserLoginActivity(RetentionTrackable, Base):
    __tablename__ = "user_login_activities"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    user_email: Mapped[str] = mapped_column(String, nullable=False, index=True)
    login_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String)
    user_agent: Mapped[Optional[str]] = mapped_column(String)
    current_ticket_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)  # Track ce tichet are deschis
    last_activity: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)  # Track ultima activitate
    
    # Relationships
    user: Mapped["User"] = relationship("User", backref="login_activities")


# Two-Factor Authentication Code - pentru login-ul admin cu 2FA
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
class VideoProgress(RetentionTrackable, Base):
    __tablename__ = "video_progress"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    user_email: Mapped[str] = mapped_column(String, nullable=False, index=True)
    application_id: Mapped[str] = mapped_column(String, ForeignKey("applications.id"), nullable=False)
    video_title: Mapped[str] = mapped_column(String, nullable=False)
    video_url: Mapped[str] = mapped_column(String, nullable=False)
    progress_percentage: Mapped[int] = mapped_column(Integer, default=0)  # 0-100
    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    access_count: Mapped[int] = mapped_column(Integer, default=1)  # numar de vizionari
    last_position: Mapped[Optional[int]] = mapped_column(Integer)  # seconds
    total_duration: Mapped[Optional[int]] = mapped_column(Integer)  # seconds
    started_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_date: Mapped[Optional[datetime]] = mapped_column(DateTime)
    last_watched_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user: Mapped["User"] = relationship("User", backref="video_progress")
    application: Mapped["Application"] = relationship("Application", backref="video_progress")


# Document Progress - tracking progres documentatie
class DocumentProgress(RetentionTrackable, Base):
    __tablename__ = "document_progress"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    user_email: Mapped[str] = mapped_column(String, nullable=False, index=True)
    application_id: Mapped[str] = mapped_column(String, ForeignKey("applications.id"), nullable=False)
    document_title: Mapped[str] = mapped_column(String, nullable=False)
    document_url: Mapped[str] = mapped_column(String, nullable=False)
    document_type: Mapped[str] = mapped_column(String)  # pdf, doc, manual, etc
    read: Mapped[bool] = mapped_column(Boolean, default=False)
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False)  # confirmare parcurgere
    access_count: Mapped[int] = mapped_column(Integer, default=1)  # numar de accesari
    started_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_date: Mapped[Optional[datetime]] = mapped_column(DateTime)
    last_accessed_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user: Mapped["User"] = relationship("User", backref="document_progress")
    application: Mapped["Application"] = relationship("Application", backref="document_progress")


# =====================================================
# VIDEO CALL & SCREEN SHARE MODELS
# =====================================================

# Video Call Settings - setari globale pentru functionalitatea video call
class VideoCallSettings(Base):
    __tablename__ = "video_call_settings"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    feature_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    max_concurrent_calls: Mapped[int] = mapped_column(Integer, default=10)
    max_call_duration_minutes: Mapped[int] = mapped_column(Integer, default=120)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    updated_by_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"))

    # SCADA: configurație transcriere Whisper (Faza 1 — migration 0073)
    transcribe_config: Mapped[Optional[dict]] = mapped_column(JSONB)

    # AquaMeet (Faza 1 — migration 0098): setările trăiesc EXCLUSIV în DB (R4)
    aquameet_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True,
                                                   server_default=text("true"))
    aquameet_max_participants: Mapped[int] = mapped_column(Integer, nullable=False, default=6,
                                                           server_default=text("6"))
    aquameet_auto_record: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True,
                                                       server_default=text("true"))
    aquameet_consent_text: Mapped[Optional[str]] = mapped_column(Text)
    # AquaMeet (migration 0099): "all" (JSON scalar) sau listă de e-mailuri permise
    aquameet_allowed_users: Mapped[Optional[dict]] = mapped_column(
        JSONB, nullable=False, default="all",
        server_default=text("'\"all\"'::jsonb"))

    # Relationship
    updated_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[updated_by_id])


# Scheduled Call - programare video call pentru un ticket
class ScheduledCall(Base):
    __tablename__ = "scheduled_calls"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    ticket_id: Mapped[str] = mapped_column(String, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False)
    agent_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    requester_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    scheduled_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=30)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending, active, completed, cancelled, missed
    meeting_room_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_by_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"))
    cancelled_by_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"))
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text)
    
    # Relationships
    ticket: Mapped["Ticket"] = relationship("Ticket", backref="scheduled_calls")
    agent: Mapped["User"] = relationship("User", foreign_keys=[agent_id], backref="agent_calls")
    requester: Mapped["User"] = relationship("User", foreign_keys=[requester_id], backref="requester_calls")
    created_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[created_by_id])
    cancelled_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[cancelled_by_id])
    sessions: Mapped[List["CallSession"]] = relationship("CallSession", back_populates="scheduled_call", cascade="all, delete-orphan")
    call_notifications: Mapped[List["CallNotification"]] = relationship("CallNotification", back_populates="scheduled_call", cascade="all, delete-orphan")


# Call Session - sesiune activa de call cu statistici
class CallSession(Base):
    __tablename__ = "call_sessions"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    # AquaMeet (0098): apelurile N-participanți NU au ScheduledCall/tichet-shim
    # → coloana devine nullable. Toate fluxurile SCADA vechi o au populată.
    scheduled_call_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("scheduled_calls.id", ondelete="CASCADE"), nullable=True)
    peer_connection_id: Mapped[Optional[str]] = mapped_column(String(100))
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    duration_seconds: Mapped[Optional[int]] = mapped_column(Integer)
    screen_shared: Mapped[bool] = mapped_column(Boolean, default=False)
    audio_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    video_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    quality_stats: Mapped[Optional[dict]] = mapped_column(JSON)
    connection_type: Mapped[Optional[str]] = mapped_column(String(50))  # 'direct', 'relay'
    ice_candidates_count: Mapped[Optional[int]] = mapped_column(Integer)
    reconnection_count: Mapped[int] = mapped_column(Integer, default=0)
    
    # Relationship
    scheduled_call: Mapped["ScheduledCall"] = relationship("ScheduledCall", back_populates="sessions")

    # SCADA: sesiuni apel cu înregistrare/transcriere/proces-verbal (Faza 1 — migration 0073)
    scada_ticket_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("scada_ticket.id", ondelete="SET NULL"))
    recording_status: Mapped[Optional[str]] = mapped_column(String(20))  # none|recording|uploaded|processing|failed
    recording_path: Mapped[Optional[str]] = mapped_column(String(500))
    transcript_path: Mapped[Optional[str]] = mapped_column(String(500))
    minutes_pdf_path: Mapped[Optional[str]] = mapped_column(String(500))
    # P5 (migration 0081): apel SCADA indiferent de tichet (apel direct = fără scada_ticket_id)
    is_scada_call: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False,
                                                server_default=text("false"))
    # Consimțământ minută (2026-11-02, paritate apeluri normale): alegerea din
    # popup-ul de consimțământ se păstrează pe sesiune — minută auto la final
    # (scada_generate_minutes) când True. SCADA forțează True la init.
    minute_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True,
                                                  server_default=text("true"))

    # AquaMeet (R3, migration 0098): tipul apelului — 'scada' (default, compatibil
    # cu rândurile vechi) sau 'aquameet'. R3: rapoartele/istoricele SCADA filtrează
    # pe call_type='scada' ca sesiunile AquaMeet să rămână invizibile acolo.
    call_type: Mapped[Optional[str]] = mapped_column(
        Enum('scada', 'aquameet', name='call_type_enum'),
        nullable=False, default='scada', server_default=text("'scada'"),
    )
    # Dacă apelul aparține unei ședințe programate AquaMeet (NULL pe instant).
    meeting_id: Mapped[Optional[str]] = mapped_column(String)

    # AquaMeet: participanți live 1:N (se umplu la join/leave) + chat persistat
    participants: Mapped[List["CallParticipant"]] = relationship(
        "CallParticipant", back_populates="session", cascade="all, delete-orphan")
    chat_messages: Mapped[List["CallChatMessage"]] = relationship(
        "CallChatMessage", back_populates="session", cascade="all, delete-orphan")


# AquaMeet (Faza 1 — migration 0098): participanți live pe o sesiune apel 1:N
class CallParticipant(Base):
    __tablename__ = "call_participants"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    call_session_id: Mapped[str] = mapped_column(String, ForeignKey("call_sessions.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[Optional[str]] = mapped_column(String)
    email: Mapped[str] = mapped_column(String, nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="participant")  # organizer|participant
    joined_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    left_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    session: Mapped["CallSession"] = relationship("CallSession", back_populates="participants")


# AquaMeet (Faza 1 — R10): chat în apel, persistat, reîncărcat la re-intrare
class CallChatMessage(Base):
    __tablename__ = "call_chat_messages"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    call_session_id: Mapped[str] = mapped_column(String, ForeignKey("call_sessions.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[Optional[str]] = mapped_column(String)
    email: Mapped[str] = mapped_column(String, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    session: Mapped["CallSession"] = relationship("CallSession", back_populates="chat_messages")


# AquaMeet (Faza 1 — migration 0098): programare echivalent Teams
class AquameetMeeting(Base):
    __tablename__ = "aquameet_meetings"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    title: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    mode: Mapped[str] = mapped_column(String(10), nullable=False, default="online")  # online|fizica
    scheduled_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=60)
    status: Mapped[str] = mapped_column(String(20), default="scheduled")  # scheduled|started|ended|cancelled
    organizer_id: Mapped[Optional[str]] = mapped_column(String)
    allow_recording: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False,
                                                  server_default=text("false"))  # consimțământ REC (R8)
    created_by: Mapped[Optional[str]] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    participants: Mapped[List["AquameetMeetingParticipant"]] = relationship(
        "AquameetMeetingParticipant", back_populates="meeting", cascade="all, delete-orphan")


# AquaMeet: participanți la programare — din platformă (user_id) + externe (email)
class AquameetMeetingParticipant(Base):
    __tablename__ = "aquameet_meeting_participants"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    meeting_id: Mapped[str] = mapped_column(String, ForeignKey("aquameet_meetings.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[Optional[str]] = mapped_column(String)
    email: Mapped[str] = mapped_column(String, nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="participant")  # organizer|participant
    rsvp_status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|accepted|declined
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    meeting: Mapped["AquameetMeeting"] = relationship("AquameetMeeting", back_populates="participants")


# Call Notification - notificari specifice pentru video calls
class CallNotification(Base):
    __tablename__ = "call_notifications"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    scheduled_call_id: Mapped[str] = mapped_column(String, ForeignKey("scheduled_calls.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    notification_type: Mapped[Optional[str]] = mapped_column(String(50))  # scheduled, reminder_5min, reminder_1min, started, missed, cancelled
    sent_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    delivered: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # Relationships
    scheduled_call: Mapped["ScheduledCall"] = relationship("ScheduledCall", back_populates="call_notifications")
    user: Mapped["User"] = relationship("User", backref="call_notifications")


# =====================================================
# FORMS & QUESTIONNAIRE MODELS
# =====================================================

class FormType(str, enum.Enum):
    TABLE = "table"              # Excel-like table form
    QUESTIONNAIRE = "questionnaire"  # Questions & answers
    INFO = "info"                # Informational (read-only)

class FormStatus(str, enum.Enum):
    ACTIVE = "active"
    CLOSED = "closed"
    DRAFT = "draft"

class QuestionType(str, enum.Enum):
    TEXT = "text"                    # Free text answer
    CHECKBOX = "checkbox"           # Predefined answers with checkboxes
    SCORE = "score"                 # Score 1-10
    TRUE_FALSE = "true_false"       # True/False
    SATISFACTION = "satisfaction"    # Satisfacator/Nesatisfacator


# Form - formularul principal
class Form(Base):
    __tablename__ = "forms"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    application_id: Mapped[str] = mapped_column(String, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    form_type: Mapped[FormType] = mapped_column(Enum(FormType, values_callable=lambda x: [e.value for e in x], create_type=False), nullable=False)
    status: Mapped[FormStatus] = mapped_column(Enum(FormStatus, values_callable=lambda x: [e.value for e in x], create_type=False), default=FormStatus.ACTIVE)
    
    # Table form config
    table_rows: Mapped[Optional[int]] = mapped_column(Integer)  # Nr randuri
    table_cols: Mapped[Optional[int]] = mapped_column(Integer)  # Nr coloane
    table_headers: Mapped[Optional[List]] = mapped_column(JSON, default=list)  # Numele coloanelor
    
    # Example first row (admin fills when creating)
    example_row: Mapped[Optional[List]] = mapped_column(JSON, default=list)  # Randul exemplu
    
    # Info form content
    info_content: Mapped[Optional[str]] = mapped_column(Text)  # HTML/Markdown content
    
    # Questionnaire config
    has_correct_answers: Mapped[bool] = mapped_column(Boolean, default=False)  # Are raspunsuri corecte?
    
    # Table visibility: False = blurred/hidden (default), True = public (visible but not editable)
    table_public_cells: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # Duplicate detection for table
    detect_duplicates: Mapped[bool] = mapped_column(Boolean, default=True)  # Detectare duplicat nume
    duplicate_columns: Mapped[Optional[List]] = mapped_column(JSON, default=list)  # Coloanele pentru detectare duplicat
    
    # Creator
    created_by_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_by_name: Mapped[Optional[str]] = mapped_column(String)
    created_by_email: Mapped[Optional[str]] = mapped_column(String)
    
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    closed_date: Mapped[Optional[datetime]] = mapped_column(DateTime)
    closed_by_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    
    # Relationships
    created_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[created_by_id])
    questions: Mapped[List["FormQuestion"]] = relationship("FormQuestion", back_populates="form", cascade="all, delete-orphan")
    table_entries: Mapped[List["FormTableEntry"]] = relationship("FormTableEntry", back_populates="form", cascade="all, delete-orphan")


# Form Question - intrebari pentru chestionare
class FormQuestion(Base):
    __tablename__ = "form_questions"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    form_id: Mapped[str] = mapped_column(String, ForeignKey("forms.id", ondelete="CASCADE"), nullable=False, index=True)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    question_type: Mapped[QuestionType] = mapped_column(Enum(QuestionType, values_callable=lambda x: [e.value for e in x], create_type=False), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, default=0)
    required: Mapped[bool] = mapped_column(Boolean, default=True)
    
    # Predefined options for checkbox type: ["Option A", "Option B", "Option C"]
    options: Mapped[Optional[List]] = mapped_column(JSON, default=list)
    
    # Correct answer(s) - for graded questionnaires
    correct_answer: Mapped[Optional[str]] = mapped_column(Text)  # JSON string or text value
    
    # Relationships
    form: Mapped["Form"] = relationship("Form", back_populates="questions")
    answers: Mapped[List["FormAnswer"]] = relationship("FormAnswer", back_populates="question", cascade="all, delete-orphan")


# Form Answer - raspunsuri de la utilizatori la intrebari
class FormAnswer(Base):
    __tablename__ = "form_answers"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    question_id: Mapped[str] = mapped_column(String, ForeignKey("form_questions.id", ondelete="CASCADE"), nullable=False, index=True)
    form_id: Mapped[str] = mapped_column(String, ForeignKey("forms.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    user_email: Mapped[str] = mapped_column(String, nullable=False)
    user_name: Mapped[str] = mapped_column(String, nullable=False)
    
    # Answer value
    answer_text: Mapped[Optional[str]] = mapped_column(Text)  # Text answer
    answer_options: Mapped[Optional[List]] = mapped_column(JSON, default=list)  # Selected checkbox options
    answer_score: Mapped[Optional[int]] = mapped_column(Integer)  # Score 1-10
    answer_bool: Mapped[Optional[bool]] = mapped_column(Boolean)  # True/False or Satisfactory
    
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    question: Mapped["FormQuestion"] = relationship("FormQuestion", back_populates="answers")
    user: Mapped["User"] = relationship("User", backref="form_answers")


# Form Table Entry - date din tabelul Excel
class FormTableEntry(Base):
    __tablename__ = "form_table_entries"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    form_id: Mapped[str] = mapped_column(String, ForeignKey("forms.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    user_email: Mapped[str] = mapped_column(String, nullable=False)
    user_name: Mapped[str] = mapped_column(String, nullable=False)
    
    row_index: Mapped[int] = mapped_column(Integer, nullable=False)
    col_index: Mapped[int] = mapped_column(Integer, nullable=False)
    cell_value: Mapped[Optional[str]] = mapped_column(Text)
    
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    form: Mapped["Form"] = relationship("Form", back_populates="table_entries")
    user: Mapped["User"] = relationship("User", backref="table_entries")


# Application User Access - acces per utilizator la aplicatii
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
class PublicVideoShare(Base):
    __tablename__ = "public_video_shares"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    token: Mapped[str] = mapped_column(String, unique=True, nullable=False, index=True)
    # FIX 2026-10-27 v2: api_key = parola iframe-ului /video-embed/{token}/{key}
    # (per video; token-ul singur NU mai e suficient pe pagina embed cu cheie)
    api_key: Mapped[Optional[str]] = mapped_column(String, nullable=True, unique=False, index=False)
    application_id: Mapped[str] = mapped_column(String, nullable=False)
    video_url: Mapped[str] = mapped_column(String, nullable=False)
    video_title: Mapped[str] = mapped_column(String, nullable=False)
    created_by_email: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


# =====================================================
# AI ASSISTANT MODELS
# =====================================================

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

class VendorTicketStatus(str, enum.Enum):
    SENT_TO_VENDOR = "sent_to_vendor"
    VENDOR_CLAIMED = "vendor_claimed"
    VENDOR_IN_PROGRESS = "vendor_in_progress"
    VENDOR_PENDING = "vendor_pending"
    VENDOR_RESOLVED = "vendor_resolved"
    VENDOR_CLOSED = "vendor_closed"
    # DEVIZ (Faza 6, Task E dar enum-ul se scrie în migrația 0089 — Task C):
    # raport constatare cu preț trimis de terț / acceptat de initiator / refuzat.
    DEVIZ_TRIMIS = "deviz_trimis"
    DEVIZ_ACCEPTAT = "deviz_acceptat"
    DEVIZ_REFUZAT = "deviz_refuzat"
    # FAZA 7 (raport rezolvare + facturare — migrația 0095): după aprobarea
    # raportului terțul încarcă factura (awaiting_invoice), apoi o trimite
    # (finalized = „Finalizat · factură trimisă", delegarea se încheie).
    AWAITING_INVOICE = "awaiting_invoice"
    FINALIZED = "finalized"


class ThirdPartyUser(Base):
    """External vendor / third-party user account"""
    __tablename__ = "third_party_users"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    username: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String, nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    company: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    password_hash: Mapped[str] = mapped_column(String, nullable=False)
    password_expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    application_id: Mapped[str] = mapped_column(String, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Optional: link to an internal User who is also a developer for this app
    linked_user_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    created_by: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    updated_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    two_factor_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    is_temp_password: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    email_notifications_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    # TERȚ SCADA (Faza 6, TASK B): cont legat de aplicația „Centru SCADA" —
    # eligible pentru delegările de tichete din dispecerizare.
    is_scada: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", index=True)

    # Relationships
    application: Mapped["Application"] = relationship("Application", backref="vendor_users")
    linked_user: Mapped[Optional["User"]] = relationship("User", backref="vendor_profile")


class VendorTicket(Base):
    """Mirror ticket delegated to a vendor"""
    __tablename__ = "vendor_tickets"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    # Faza 6 (TASK C): delegare PORTAL (original_ticket_id) sau SCADA
    # (scada_ticket_id) — XOR `ck_vendor_ticket_owner` (nu ambele, nici niciuna).
    original_ticket_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=True, index=True)
    vendor_id: Mapped[str] = mapped_column(String, ForeignKey("third_party_users.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    # Tichetul SCADA de origen (setat doar pe delegările „Trimite către terți";
    # migrația 0089 — FK ON DELETE CASCADE + partial-unique pe stările active).
    scada_ticket_id: Mapped[Optional[str]] = mapped_column(
        String, ForeignKey("scada_ticket.id", ondelete="CASCADE"), nullable=True, index=True)

    # Mirrored fields from original ticket
    title: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    ticket_type: Mapped[TicketType] = mapped_column(Enum(TicketType), nullable=False)
    priority: Mapped[TicketPriority] = mapped_column(Enum(TicketPriority), default=TicketPriority.MEDIUM)
    status: Mapped[VendorTicketStatus] = mapped_column(
        Enum(VendorTicketStatus, values_callable=lambda x: [e.value for e in x], create_type=False),
        default=VendorTicketStatus.SENT_TO_VENDOR
    )

    # SLA from original ticket
    sla_due_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    sla_breached: Mapped[bool] = mapped_column(Boolean, default=False)

    # Context provided by agent when delegating
    agent_context: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Include requester in chat toggle
    include_requester_in_chat: Mapped[bool] = mapped_column(Boolean, default=False)

    # Resolution report from vendor
    resolution_report: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Reopen request fields
    reopen_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    reopen_request_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reopen_requested_by: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    reopen_requested_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    reopen_rejected: Mapped[bool] = mapped_column(Boolean, default=False)
    reopen_rejected_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Vendor SLA extension request fields
    sla_extension_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    sla_extension_requested_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    sla_extension_new_due_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    sla_extension_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sla_extension_decided: Mapped[bool] = mapped_column(Boolean, default=False)
    sla_extension_approved: Mapped[bool] = mapped_column(Boolean, default=False)
    sla_extension_decided_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    sla_extension_decided_by: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    sla_extended_by_vendor_name: Mapped[Optional[str]] = mapped_column(String, nullable=True)

    # Application context
    application_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    application_name: Mapped[Optional[str]] = mapped_column(String, nullable=True)

    # Faza 6 amendament (escaladare): istoric chat = tertul vede mesajele
    # agentului (da/nu — toggle în „Vizibilitate Doc").
    history_chat_visible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False,
                                                       server_default="false")

    # DEVIZ (Faza 6, Task E; coloanele din migrația 0089 — raport constatare cu preț)
    deviz_file_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    deviz_price_ron: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    deviz_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    deviz_submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    # Migrația 0091: data/ora deciziei (aprobare/refuz) — tertul o afișează pe
    # cardul deviz; portalul o sincronizează via sync_deviz_decision.
    deviz_decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    claimed_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    resolved_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Relationships
    original_ticket: Mapped[Optional["Ticket"]] = relationship("Ticket", backref="vendor_tickets")
    scada_ticket: Mapped[Optional["ScadaTicket"]] = relationship("ScadaTicket", backref="vendor_delegations")
    vendor: Mapped["ThirdPartyUser"] = relationship("ThirdPartyUser", backref="assigned_tickets")
    agent: Mapped["User"] = relationship("User", backref="delegated_vendor_tickets")
    chat_messages: Mapped[List["VendorChatMessage"]] = relationship("VendorChatMessage", back_populates="vendor_ticket", cascade="all, delete-orphan")


class VendorChatMessage(Base):
    """Isolated chat between vendor, agent, and optionally requester"""
    __tablename__ = "vendor_chat_messages"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    vendor_ticket_id: Mapped[str] = mapped_column(String, ForeignKey("vendor_tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    sender_type: Mapped[str] = mapped_column(String, nullable=False)  # 'vendor', 'agent', 'requester'
    sender_id: Mapped[str] = mapped_column(String, nullable=False)
    sender_name: Mapped[str] = mapped_column(String, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    attachments: Mapped[Optional[List]] = mapped_column(JSON, default=list)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    vendor_ticket: Mapped["VendorTicket"] = relationship("VendorTicket", back_populates="chat_messages")


# =====================================================
# PROCESS MODELS
# =====================================================

class Process(Base):
    __tablename__ = "processes"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    icon: Mapped[str] = mapped_column(String(100), default="Cog")
    image_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="active")  # active, inactive
    visibility: Mapped[str] = mapped_column(String(50), default="all")  # all, selected
    allowed_roles: Mapped[Optional[List]] = mapped_column(JSON, default=list)
    requires_upload: Mapped[bool] = mapped_column(Boolean, default=True)
    accepted_file_types: Mapped[Optional[List]] = mapped_column(JSON, default=lambda: [".xml", ".dbf"])
    process_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # e.g. "process406", "custom"
    config: Mapped[Optional[dict]] = mapped_column(JSON, default=dict)  # process-specific configuration
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user_access_list: Mapped[List["ProcessUserAccess"]] = relationship("ProcessUserAccess", back_populates="process", cascade="all, delete-orphan")
    executions: Mapped[List["ProcessExecution"]] = relationship("ProcessExecution", back_populates="process", cascade="all, delete-orphan")


class ProcessUserAccess(Base):
    __tablename__ = "process_user_access"
    __table_args__ = (UniqueConstraint("process_id", "user_id", name="uq_process_user_access"),)
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    process_id: Mapped[str] = mapped_column(String, ForeignKey("processes.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    granted_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)  # email of admin who granted access
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    process: Mapped["Process"] = relationship("Process", back_populates="user_access_list")
    user: Mapped["User"] = relationship("User")


class ProcessExecution(Base):
    __tablename__ = "process_executions"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    process_id: Mapped[str] = mapped_column(String, ForeignKey("processes.id", ondelete="CASCADE"), nullable=False, index=True)
    triggered_by: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="pending")  # pending, running, completed, failed, cancelled
    progress: Mapped[int] = mapped_column(Integer, default=0)  # 0-100
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    input_files: Mapped[Optional[List]] = mapped_column(JSON, default=list)  # list of uploaded file paths
    output_files: Mapped[Optional[List]] = mapped_column(JSON, default=list)  # list of generated file paths
    result_data: Mapped[Optional[dict]] = mapped_column(JSON, default=dict)  # result metadata
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    log_output: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    celery_task_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    process: Mapped["Process"] = relationship("Process", back_populates="executions")
    user: Mapped["User"] = relationship("User")


class SLAExtensionHistory(Base):
    """History of SLA extension actions"""
    __tablename__ = "sla_extension_history"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    ticket_id: Mapped[str] = mapped_column(String, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    vendor_ticket_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("vendor_tickets.id", ondelete="SET NULL"), nullable=True)
    extended_by_id: Mapped[str] = mapped_column(String, nullable=False)
    extended_by_name: Mapped[str] = mapped_column(String, nullable=False)
    old_due_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    new_due_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class VendorTransferHistory(Base):
    """Audit log for vendor-to-vendor ticket transfers."""
    __tablename__ = "vendor_transfer_history"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    vendor_ticket_id: Mapped[str] = mapped_column(String, ForeignKey("vendor_tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    original_ticket_id: Mapped[Optional[str]] = mapped_column(String, nullable=True, index=True)
    from_vendor_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    from_vendor_name: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    to_vendor_id: Mapped[str] = mapped_column(String, nullable=False)
    to_vendor_name: Mapped[str] = mapped_column(String, nullable=False)
    transferred_by: Mapped[str] = mapped_column(String, nullable=False)  # 'vendor', 'agent'
    transferred_by_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    transferred_by_name: Mapped[str] = mapped_column(String, nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    application_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# =====================================================
# VENDOR ENHANCEMENT MODELS (2026-06-26)
# =====================================================

class VendorInternalNote(Base):
    """Internal notes on vendor tickets — visible to same-app vendors + agent."""
    __tablename__ = "vendor_internal_notes"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    ticket_id: Mapped[str] = mapped_column(String, ForeignKey("vendor_tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    application_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    author_id: Mapped[str] = mapped_column(String, nullable=False)
    author_type: Mapped[str] = mapped_column(String, nullable=False)  # 'vendor' or 'agent'
    author_name: Mapped[str] = mapped_column(String, nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    is_solution: Mapped[bool] = mapped_column(Boolean, default=False)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class VendorChatReadState(Base):
    """Read state per chat participant — for read receipts."""
    __tablename__ = "vendor_chat_read_state"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    ticket_id: Mapped[str] = mapped_column(String, ForeignKey("vendor_tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    reader_type: Mapped[str] = mapped_column(String, nullable=False)  # 'vendor' or 'agent'
    reader_id: Mapped[str] = mapped_column(String, nullable=False)
    last_read_message_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    last_read_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# =====================================================
# CAIET DE SARCINI (Specifications Documents)
# =====================================================

class CaietStatus(str, enum.Enum):
    DRAFT = "draft"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    EXPORTED = "exported"


class CaietSettings(Base):
    """Global Caiet de Sarcini settings (separate AI config)"""
    __tablename__ = "caiet_settings"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    feature_enabled: Mapped[bool] = mapped_column(Boolean, default=False)

    # AI model override (uses AI connection from AISettings but own model/params)
    ai_model: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    ai_temperature: Mapped[Optional[float]] = mapped_column(Integer, default=7)  # stored as int *10
    ai_max_tokens: Mapped[int] = mapped_column(Integer, default=4096)
    ai_ctx_size: Mapped[int] = mapped_column(Integer, default=8192)
    ai_reasoning_effort: Mapped[Optional[str]] = mapped_column(String, default="medium")  # low, medium, high

    system_prompt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    default_template_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)

    # Multi-agent pipeline settings
    agent_mode_enabled: Mapped[bool] = mapped_column(Boolean, default=False)  # Enable multi-agent pipeline
    agent_ai_validation: Mapped[bool] = mapped_column(Boolean, default=True)  # Use AI for validation (vs rule-based only)
    agent_max_retries: Mapped[int] = mapped_column(Integer, default=3)  # Max retries per zone
    agent_force_edit_all: Mapped[bool] = mapped_column(Boolean, default=True)  # Force AI to edit all zones
    agent_interactive_mode: Mapped[bool] = mapped_column(Boolean, default=True)  # Enable clarification questions
    agent_fast_mode: Mapped[bool] = mapped_column(Boolean, default=False)  # Fast mode: 2 AI calls instead of 6+

    # caiet-v2 engine parameters (2026-10-29; admin panel «Parametri motor v2»).
    # NULL = not set -> runner falls back to ENV CAIET_V2_* / built-in defaults.
    writer_concurrency: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)      # 1-16
    intake_max_questions: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)   # 1-30
    intake_per_chunk: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)       # 1-8
    max_clarify_rounds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)     # 1-6
    structure_round_enabled: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    review_questions_enabled: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    quota_per_day: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)          # 1-500

    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    updated_by_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class CaietTemplate(Base):
    """Templates for Caiet de Sarcini documents"""
    __tablename__ = "caiet_templates"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String, nullable=False)
    category: Mapped[str] = mapped_column(String, default="general")
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # HTML body content from DOCX
    file_path: Mapped[Optional[str]] = mapped_column(String, nullable=True)  # Original DOCX path
    header_html: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # Parsed header from DOCX
    footer_html: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # Parsed footer from DOCX
    structure_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON structure for AI context
    original_filename: Mapped[Optional[str]] = mapped_column(String, nullable=True)  # Original uploaded filename
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)

    # ── Caiet v2 columns (Amendment 1: additive; legacy header/footer_html stay) ──
    template_docx_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    zones_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    # Incident 2026-10-29: last 5 zone-map versions (newest first) — recovery
    # source for destructive PUT /zone-map calls.
    zones_json_history: Mapped[Optional[list]] = mapped_column(JSON, nullable=True, default=list)
    template_docx_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    ast_schema_version: Mapped[Optional[str]] = mapped_column(String(8), default="2.0")
    v2_status: Mapped[Optional[str]] = mapped_column(String(20), default="uploaded")
    version: Mapped[Optional[int]] = mapped_column(Integer, default=1)

    created_by_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CaietSarcini(Base):
    """A Caiet de Sarcini document"""
    __tablename__ = "caiet_sarcini"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    title: Mapped[str] = mapped_column(String, nullable=False, default="Caiet de Sarcini Nou")
    status: Mapped[str] = mapped_column(String, default=CaietStatus.DRAFT.value)
    content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON editor content
    template_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("caiet_templates.id", ondelete="SET NULL"), nullable=True)

    # AI chat messages for this document
    ai_messages: Mapped[Optional[list]] = mapped_column(JSON, default=list)

    # Track AI-modified ranges for green highlighting
    ai_ranges: Mapped[Optional[list]] = mapped_column(JSON, default=list)

    created_by_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by_email: Mapped[str] = mapped_column(String, nullable=False)
    created_by_name: Mapped[Optional[str]] = mapped_column(String, nullable=True)

    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    exported_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class CaietUserAccess(Base):
    """Which users have access to Caiet de Sarcini feature"""
    __tablename__ = "caiet_user_access"
    __table_args__ = (
        UniqueConstraint('user_email', name='uq_caiet_user_email'),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_email: Mapped[str] = mapped_column(String, nullable=False, index=True)
    user_name: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    granted_by_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# =====================================================
# CAIET V2 (native-DOCX rebuild — see docs/CAIET_V2_MASTER_PLAN.md SS8)
# Additive-only: legacy caiet_* tables/columns are untouched.
# =====================================================

class CaietGenerationState(str, enum.Enum):
    """FSM states for caiet v2 generation jobs (plan SS10.1)."""
    QUEUED = "queued"
    RUNNING = "running"
    CLARIFY_WAIT = "clarify_wait"
    DONE = "done"
    FAILED = "failed"
    PARTIAL = "partial"


class CaietGenerationJob(Base):
    """Generation job for caiet v2 (orchestrator FSM state)."""
    __tablename__ = "caiet_generation_jobs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    caiet_id: Mapped[str] = mapped_column(String, ForeignKey("caiet_sarcini.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str] = mapped_column(String, nullable=False)  # users.id (VARCHAR FK — Amendment 1 §2)
    state: Mapped[str] = mapped_column(String, default=CaietGenerationState.QUEUED.value, nullable=False)
    artifact_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    token_usage: Mapped[dict] = mapped_column(JSON, default=lambda: {"input": 0, "output": 0})
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)


class CaietArtifact(Base):
    """Generated DOCX artifact (storage-of-record on filesystem; DB holds path+sha)."""
    __tablename__ = "caiet_artifacts"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    caiet_id: Mapped[str] = mapped_column(String, ForeignKey("caiet_sarcini.id", ondelete="CASCADE"), nullable=False)
    job_id: Mapped[str] = mapped_column(String, ForeignKey("caiet_generation_jobs.id", ondelete="CASCADE"), nullable=False, unique=True)
    file_path: Mapped[str] = mapped_column(String, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    zone_counts: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)


# ── Canvas Studio ─────────────────────────────────────────────────────────────

class CanvasProject(Base):
    """A design project in the Canvas Studio (Canva-like editor)."""
    __tablename__ = "canvas_projects"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="Proiect fara titlu")
    thumbnail_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    canvas_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    owner_email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    width: Mapped[int] = mapped_column(Integer, nullable=False, default=800)
    height: Mapped[int] = mapped_column(Integer, nullable=False, default=600)
    is_template: Mapped[bool] = mapped_column(Boolean, default=False)
    category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, default="Prezentare")
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default="")
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    shares: Mapped[List["CanvasProjectShare"]] = relationship(
        "CanvasProjectShare", back_populates="project", cascade="all, delete-orphan"
    )


class CanvasProjectShare(Base):
    """Share record for a Canvas project — links a project to a recipient user."""
    __tablename__ = "canvas_project_shares"
    __table_args__ = (
        UniqueConstraint("project_id", "shared_with_email", name="uq_canvas_share"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String, ForeignKey("canvas_projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shared_with_email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    permission: Mapped[str] = mapped_column(String(20), nullable=False, default="view")
    shared_by_email: Mapped[str] = mapped_column(String(255), nullable=False)
    shared_by_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    project: Mapped["CanvasProject"] = relationship("CanvasProject", back_populates="shares")


# =====================================================
# QUIZ / POOL INTERACTIVE SYSTEM
# Kahoot-style: quiz cu optiuni, open-text live, licitatie
# =====================================================

class QuizType(str, enum.Enum):
    QUIZ = "quiz"           # Intrebari cu optiuni + raspuns corect + scor + timp
    OPEN_TEXT = "open_text" # Intrebari deschise, raspunsuri afisate live
    AUCTION = "auction"     # Licitatie anonima cu puncte


class QuizStatus(str, enum.Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    CLOSED = "closed"


class QuizSessionStatus(str, enum.Enum):
    WAITING = "waiting"
    ACTIVE = "active"
    ENDED = "ended"


class QuizQuestionType(str, enum.Enum):
    MULTIPLE_CHOICE = "multiple_choice"
    TRUE_FALSE = "true_false"
    OPEN_TEXT = "open_text"
    AUCTION = "auction"


class Quiz(Base):
    __tablename__ = "quizzes"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    quiz_type: Mapped[str] = mapped_column(String(50), nullable=False, default="quiz")
    is_anonymous: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    allow_reactions: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    show_leaderboard: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    time_limit_per_question: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    total_points: Mapped[int] = mapped_column(Integer, nullable=False, default=1000)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="draft")
    created_by_id: Mapped[Optional[str]] = mapped_column(
        String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_by_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    process_id: Mapped[Optional[str]] = mapped_column(
        String, ForeignKey("processes.id", ondelete="SET NULL"), nullable=True
    )
    config: Mapped[Optional[dict]] = mapped_column(JSON, default=dict)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_date: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationships
    questions: Mapped[List["QuizQuestion"]] = relationship(
        "QuizQuestion", back_populates="quiz",
        cascade="all, delete-orphan", order_by="QuizQuestion.order_index"
    )
    sessions: Mapped[List["QuizSession"]] = relationship(
        "QuizSession", back_populates="quiz", cascade="all, delete-orphan"
    )
    invitations: Mapped[List["QuizInvitation"]] = relationship(
        "QuizInvitation", back_populates="quiz", cascade="all, delete-orphan"
    )
    created_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[created_by_id])


class QuizQuestion(Base):
    __tablename__ = "quiz_questions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    quiz_id: Mapped[str] = mapped_column(
        String, ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    question_type: Mapped[str] = mapped_column(String(50), nullable=False, default="multiple_choice")
    time_limit: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    points: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    max_bid: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_revealed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    config: Mapped[Optional[dict]] = mapped_column(JSON, default=dict)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    quiz: Mapped["Quiz"] = relationship("Quiz", back_populates="questions")
    options: Mapped[List["QuizOption"]] = relationship(
        "QuizOption", back_populates="question",
        cascade="all, delete-orphan", order_by="QuizOption.order_index"
    )
    answers: Mapped[List["QuizAnswer"]] = relationship(
        "QuizAnswer", back_populates="question", cascade="all, delete-orphan"
    )


class QuizOption(Base):
    __tablename__ = "quiz_options"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    question_id: Mapped[str] = mapped_column(
        String, ForeignKey("quiz_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    option_text: Mapped[str] = mapped_column(Text, nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Relationships
    question: Mapped["QuizQuestion"] = relationship("QuizQuestion", back_populates="options")


class QuizSession(Base):
    __tablename__ = "quiz_sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    quiz_id: Mapped[str] = mapped_column(
        String, ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    access_code: Mapped[Optional[str]] = mapped_column(String(10), nullable=True, index=True)
    access_code_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="waiting")
    current_question_id: Mapped[Optional[str]] = mapped_column(
        String, ForeignKey("quiz_questions.id", ondelete="SET NULL"), nullable=True
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    quiz: Mapped["Quiz"] = relationship("Quiz", back_populates="sessions")
    participants: Mapped[List["QuizParticipant"]] = relationship(
        "QuizParticipant", back_populates="session", cascade="all, delete-orphan"
    )
    current_question: Mapped[Optional["QuizQuestion"]] = relationship(
        "QuizQuestion", foreign_keys=[current_question_id]
    )


class QuizParticipant(Base):
    __tablename__ = "quiz_participants"
    __table_args__ = (UniqueConstraint("session_id", "user_id", name="uq_quiz_participant_user"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(
        String, ForeignKey("quiz_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[Optional[str]] = mapped_column(
        String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    is_anonymous: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    total_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    joined_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    session: Mapped["QuizSession"] = relationship("QuizSession", back_populates="participants")
    user: Mapped[Optional["User"]] = relationship("User")
    answers: Mapped[List["QuizAnswer"]] = relationship(
        "QuizAnswer", back_populates="participant", cascade="all, delete-orphan"
    )
    reactions: Mapped[List["QuizReaction"]] = relationship(
        "QuizReaction", back_populates="participant", cascade="all, delete-orphan"
    )


class QuizAnswer(Base):
    __tablename__ = "quiz_answers"
    __table_args__ = (UniqueConstraint("question_id", "participant_id", name="uq_quiz_answer"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(
        String, ForeignKey("quiz_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[str] = mapped_column(
        String, ForeignKey("quiz_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    participant_id: Mapped[str] = mapped_column(
        String, ForeignKey("quiz_participants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    answer_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    option_id: Mapped[Optional[str]] = mapped_column(
        String, ForeignKey("quiz_options.id", ondelete="SET NULL"), nullable=True
    )
    bid_amount: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_correct: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    score_earned: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    response_time_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    question: Mapped["QuizQuestion"] = relationship("QuizQuestion", back_populates="answers")
    participant: Mapped["QuizParticipant"] = relationship("QuizParticipant", back_populates="answers")
    option: Mapped[Optional["QuizOption"]] = relationship("QuizOption")
    reactions: Mapped[List["QuizReaction"]] = relationship(
        "QuizReaction", back_populates="answer", cascade="all, delete-orphan"
    )


class QuizReaction(Base):
    __tablename__ = "quiz_reactions"
    __table_args__ = (UniqueConstraint("answer_id", "participant_id", name="uq_quiz_reaction"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    answer_id: Mapped[str] = mapped_column(
        String, ForeignKey("quiz_answers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    participant_id: Mapped[str] = mapped_column(
        String, ForeignKey("quiz_participants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reaction: Mapped[str] = mapped_column(String(50), nullable=False)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    answer: Mapped["QuizAnswer"] = relationship("QuizAnswer", back_populates="reactions")
    participant: Mapped["QuizParticipant"] = relationship("QuizParticipant", back_populates="reactions")


class QuizInvitation(Base):
    __tablename__ = "quiz_invitations"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    quiz_id: Mapped[str] = mapped_column(
        String, ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    session_id: Mapped[Optional[str]] = mapped_column(
        String, ForeignKey("quiz_sessions.id", ondelete="SET NULL"), nullable=True
    )
    invited_email: Mapped[str] = mapped_column(String(255), nullable=False)
    invited_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    invite_token: Mapped[Optional[str]] = mapped_column(String(100), unique=True, nullable=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    accessed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Relationships
    quiz: Mapped["Quiz"] = relationship("Quiz", back_populates="invitations")


# ==================== THEME MODELS ====================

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


# ==================== AQUAKEYS MODELS ====================
# NOTE: id/license_id columns are `uuid` in PostgreSQL (see
# migrations/add_aquakeys_tables.sql). UUID(as_uuid=False) binds/returns them
# as plain strings and avoids "operator does not exist: uuid = character
# varying" errors (same rationale as the Theme model above).

class AquaKeyLicense(Base):
    __tablename__ = "aquakeys_licenses"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    app_id: Mapped[str] = mapped_column(String, default="aquakeys", index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    image_url: Mapped[Optional[str]] = mapped_column(String(500))
    vendor: Mapped[Optional[str]] = mapped_column(String(255))
    license_key_encrypted: Mapped[Optional[str]] = mapped_column(Text)
    cost: Mapped[Optional[float]] = mapped_column(Numeric(10, 2))
    currency: Mapped[Optional[str]] = mapped_column(String(3), default="RON")
    # v3.4b: start_date becomes OPTIONAL — NULL when cost_basis='per_person'
    # (framework contract: periods live on the assignees, not on the license).
    # Migration: migrations/add_aquakeys_start_date_nullable.sql
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)  # NULL = perpetual license
    auto_renew: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)
    alert_thresholds: Mapped[Optional[list]] = mapped_column(JSON, default=lambda: [30, 14, 7])
    last_alert_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    # Total seats (NULL = unlimited / no seat tracking)
    total_seats: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    # Multi-key: same email may hold several rows in this license (e.g.
    # lifetime + monthly subscription) as long as (start, end, custom_data)
    # tuples differ. Seats count ROWS when ON, unique emails when OFF.
    allow_multiple_assignments: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    # REAL billing cycle (HOTFIX v3.3) — replaces the notes-guessing heuristic.
    # One of: 'monthly'|'annual'|'2y'|'3y'|'5y'|'custom' (custom needs
    # cycle_months 1..120). Legacy rows default to 'annual' via migration.
    billing_cycle: Mapped[str] = mapped_column(
        String(20), default="annual", nullable=False
    )
    # Cycle length in months — required (1..120) ONLY when billing_cycle='custom'.
    cycle_months: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    # Cost model (HOTFIX v3.4):
    #   'per_cycle'  (default) — cost e preț pe ciclu facturare (logică v3.3)
    #   'per_person'           — contract cadru: cost pe persoană pentru N ani;
    #                            start/end rămân la nivel de persoană, license-level
    #                            dates nu mai semnalează perennitate.
    cost_basis: Mapped[str] = mapped_column(String(20), default="per_cycle", nullable=False)
    # Contract duration in years (>= 0.1, zecimale ok ex 2.5) — ONLY per_person.
    contract_years: Mapped[Optional[float]] = mapped_column(Numeric(5, 2), nullable=True)
    # Perpetual amortization horizon in years (per_cycle, no end_date). UI default 5.
    amort_years_perpetual: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    assignees: Mapped[List["AquaKeyLicenseAssignee"]] = relationship(
        "AquaKeyLicenseAssignee", back_populates="license", cascade="all, delete-orphan"
    )
    alerts: Mapped[List["AquaKeyAlertHistory"]] = relationship(
        "AquaKeyAlertHistory", back_populates="license", cascade="all, delete-orphan"
    )
    documents: Mapped[List["AquaKeyDocument"]] = relationship(
        "AquaKeyDocument", back_populates="license", cascade="all, delete-orphan"
    )
    comments: Mapped[List["AquaKeyComment"]] = relationship(
        "AquaKeyComment", back_populates="license", cascade="all, delete-orphan"
    )
    card_image: Mapped[Optional["AquaKeyCardImage"]] = relationship(
        "AquaKeyCardImage", back_populates="license", cascade="all, delete-orphan",
        uselist=False,
    )


class AquaKeyLicenseAssignee(Base):
    __tablename__ = "aquakeys_license_assignees"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    license_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("aquakeys_licenses.id", ondelete="CASCADE"), index=True
    )
    user_email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    user_id: Mapped[Optional[str]] = mapped_column(String)
    full_name: Mapped[Optional[str]] = mapped_column(String(255))
    start_date: Mapped[Optional[date]] = mapped_column(Date)
    end_date: Mapped[Optional[date]] = mapped_column(Date)
    # Custom-field values keyed by AquaKeysCustomField.key (ex "cf_departament").
    # Keys never disappear on cf delete (soft-delete) — data stays orphan-safe.
    custom_data: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    assigned_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    assigned_by: Mapped[str] = mapped_column(String(255), nullable=False)

    license: Mapped["AquaKeyLicense"] = relationship("AquaKeyLicense", back_populates="assignees")


class AquaKeysCustomField(Base):
    """Admin-defined custom field attached to every AquaKeys assignee.

    key = 'cf_' + slug(label) — generated ONCE at create and NEVER renamed
    afterwards (PATCH only accepts label/options/is_active/sort_order).
    Renaming would orphan the values stored under this key inside
    aquakeys_license_assignees.custom_data.
    """
    __tablename__ = "aquakeys_custom_fields"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    key: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)  # slug cu prefix cf_
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False, default="text")  # text|number|date|select
    options: Mapped[Optional[list]] = mapped_column(JSON)  # pentru select: ["Cluj", "Timișoara"]
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_by: Mapped[Optional[str]] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class AquaKeyAlertHistory(Base):
    __tablename__ = "aquakeys_alert_history"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    license_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("aquakeys_licenses.id", ondelete="CASCADE"), index=True
    )
    threshold_days: Mapped[int] = mapped_column(Integer, nullable=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    recipients: Mapped[list] = mapped_column(JSON, nullable=False)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    # Grupul de expirare: 'license' = expirarea licenței; 'a:<assignee_row_id>' =
    # expirarea personală a unui asginate (per_person) — dedup separat per grup.
    group_key: Mapped[str] = mapped_column(String(64), default="license", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="sent")

    license: Mapped["AquaKeyLicense"] = relationship("AquaKeyLicense", back_populates="alerts")


class AquaKeyDocument(Base):
    __tablename__ = "aquakeys_documents"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    license_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("aquakeys_licenses.id", ondelete="CASCADE"), index=True
    )
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    original_name: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size: Mapped[Optional[int]] = mapped_column(BigInteger)
    mime_type: Mapped[Optional[str]] = mapped_column(String(100))
    uploaded_by: Mapped[str] = mapped_column(String(255), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    license: Mapped["AquaKeyLicense"] = relationship("AquaKeyLicense", back_populates="documents")


class AquaKeyComment(Base):
    __tablename__ = "aquakeys_comments"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    license_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("aquakeys_licenses.id", ondelete="CASCADE"), index=True
    )
    author_email: Mapped[str] = mapped_column(String(255), nullable=False)
    author_role: Mapped[str] = mapped_column(String(50), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    license: Mapped["AquaKeyLicense"] = relationship("AquaKeyLicense", back_populates="comments")


class AquaKeyImportTemplate(Base):
    __tablename__ = "aquakeys_import_templates"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    license_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("aquakeys_licenses.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    mapping: Mapped[dict] = mapped_column(JSON, nullable=False)
    date_logic: Mapped[Optional[dict]] = mapped_column(JSON)
    name_split_logic: Mapped[Optional[dict]] = mapped_column(JSON)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AquaKeyAlertConfig(Base):
    """Per-license alert configuration (thresholds + notification routing)."""
    __tablename__ = "aquakeys_alert_configs"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    license_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("aquakeys_licenses.id", ondelete="CASCADE"),
        index=True, unique=True,
    )
    threshold_30_days: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    threshold_14_days: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    threshold_7_days: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_admin: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_user: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_in_app: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    license: Mapped["AquaKeyLicense"] = relationship("AquaKeyLicense")


class AquaKeyCardImage(Base):
    """Per-license card visual settings: image + blur + gradient."""
    __tablename__ = "aquakeys_card_images"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    license_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("aquakeys_licenses.id", ondelete="CASCADE"),
        index=True, unique=True,
    )
    image_url: Mapped[Optional[str]] = mapped_column(String(500))
    blur_opacity: Mapped[float] = mapped_column(Numeric(3, 2), default=0.30, nullable=False)
    gradient_from: Mapped[str] = mapped_column(String(50), default="amber-500", nullable=False)
    gradient_to: Mapped[str] = mapped_column(String(50), default="orange-500", nullable=False)
    text_color: Mapped[str] = mapped_column(String(7), default="#ffffff", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    license: Mapped["AquaKeyLicense"] = relationship("AquaKeyLicense", back_populates="card_image")


class AquaKeysSettings(Base):
    __tablename__ = "aquakeys_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    default_alert_thresholds: Mapped[list] = mapped_column(JSON, default=lambda: [30, 14, 7])
    cron_schedule: Mapped[str] = mapped_column(String(50), default="0 9 * * *")
    email_template_expiring: Mapped[str] = mapped_column(String(100), default="license_expiring")
    email_template_expired: Mapped[str] = mapped_column(String(100), default="license_expired")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AquaKeyLicenseManager(Base):
    """AquaKeys license manager — o persoana responsabilă (email, cu sau fără cont)
    atribuită unei licențe. Primește mailuri cu pragurile de expirare."""
    __tablename__ = "aquakeys_license_managers"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    license_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("aquakeys_licenses.id", ondelete="CASCADE"), index=True
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    user_id: Mapped[Optional[str]] = mapped_column(String)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    license: Mapped["AquaKeyLicense"] = relationship("AquaKeyLicense")


class AquaKeyAlertRule(Base):
    """Regulile de alertare per licență: praguri de zile + emailuri extra + on/off.

    Dacă nu există rând pentru o licență, AlertService folosește DEFAULT_ALERT_RULES.
    threshold 0 în istoric = mesajul „Licență expirată" (un singur mail cu dedup).
    """
    __tablename__ = "aquakeys_alert_rules"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    license_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("aquakeys_licenses.id", ondelete="CASCADE"),
        index=True, unique=True,
    )
    thresholds: Mapped[Optional[list]] = mapped_column(JSON)  # ex [28, 14, 7, 1]
    extra_emails: Mapped[Optional[list]] = mapped_column(JSON)  # ex ["conta@firma.ro"]
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # OFF → mailurile de alertă merg doar la manageri + emailuri extra (nu la asginați).
    notify_assignees: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    license: Mapped["AquaKeyLicense"] = relationship("AquaKeyLicense")


# =====================================================
# SCADA DISPATCH (Centru SCADA) MODELS
# =====================================================
# Faza 1 — schema din migrations/0073_scada_dispatch.sql (sursa de adevăr DDL).
# PK-urile sunt String cu uuid4, identic cu restul fișierului.

class ScadaLevel(str, enum.Enum):
    OPERATOR = "operator"
    DISPATCHER = "dispatcher"
    AUTOMATIST = "automatist"
    SEF_SCADA = "sef_scada"

class ScadaAlertType(str, enum.Enum):
    AVARIE = "avarie"
    DEFECTIUNE = "defectiune"
    REGLAJ = "reglaj"
    MENTENANTA = "mentenanta"
    CERERE = "cerere"

class ScadaPriority(str, enum.Enum):
    P1 = "P1"; P2 = "P2"; P3 = "P3"

class ScadaStatus(str, enum.Enum):
    NEW = "NEW"; OPEN = "OPEN"; IN_PROGRESS = "IN_PROGRESS"
    PENDING = "PENDING"; RESOLVED = "RESOLVED"; CLOSED = "CLOSED"

class ScadaLocation(Base):
    """Locație SCADA (Buziaș, Deta, Sânnicolau Mare, Jimbolia, Lugoj)."""
    __tablename__ = "scada_location"
    __table_args__ = (
        UniqueConstraint("nume", name="scada_location_nume_key"),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    nume: Mapped[str] = mapped_column(String(120), nullable=False)
    responsabil: Mapped[Optional[str]] = mapped_column(String(200))
    contacte: Mapped[list] = mapped_column(JSONB, nullable=False, server_default=text("'[]'::jsonb"), default=list)  # [{nume, telefon, functie}]
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False,
                                         server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class ScadaProfile(Base):
    """Profil SCADA legat opțional la un cont User (admin_user_ref)."""
    __tablename__ = "scada_profile"
    __table_args__ = (
        CheckConstraint(text("scada_level IN ('operator','dispatcher','automatist','sef_scada')"),
                        name="scada_profile_scada_level_check"),
        CheckConstraint(text("recording_override IN ('required','optional')"),
                        name="scada_profile_recording_override_check"),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    username: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)  # repetabil intenționat
    prenume: Mapped[Optional[str]] = mapped_column(String(120))
    nume: Mapped[Optional[str]] = mapped_column(String(120))
    scada_level: Mapped[str] = mapped_column(String(20), nullable=False)   # values of ScadaLevel
    password_hash: Mapped[Optional[str]] = mapped_column(String(255))
    admin_user_ref: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"))
    show_all_location_tickets: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    show_all_automatist_tickets: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    recording_override: Mapped[Optional[str]] = mapped_column(String(12))  # 'required'|'optional'|None
    # FAZA 7 (migrația 0095): drepturi granulare — can_view_vendors /
    # can_view_all_tickets / can_interact_all_tickets / can_view_kpi
    # (extensibil). Backfill: automatist=can_view_vendors, sef_scada=toate.
    grants: Mapped[dict] = mapped_column(JSONB, nullable=False,
                                         server_default=text("'{}'::jsonb"), default=dict)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    admin_user: Mapped[Optional["User"]] = relationship("User", foreign_keys=[admin_user_ref])

class ScadaAssignment(Base):
    """Profil↔locație (partial UNIQUE doar pe is_active=True)."""
    __tablename__ = "scada_assignment"
    __table_args__ = (
        Index("uq_scada_assignment_active", "profile_id", "location_id", unique=True,
              postgresql_where=text("is_active")),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    profile_id: Mapped[str] = mapped_column(String, ForeignKey("scada_profile.id", ondelete="CASCADE"), nullable=False)
    location_id: Mapped[str] = mapped_column(String, ForeignKey("scada_location.id", ondelete="CASCADE"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    assigned_by: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class ScadaTicket(Base):
    """Tichet de alarmă SCADA — formatul tichetului AquaFlow + câmpuri specifice."""
    __tablename__ = "scada_ticket"
    __table_args__ = (
        CheckConstraint(text("status IN ('NEW','OPEN','IN_PROGRESS','PENDING','RESOLVED','CLOSED')"),
                        name="scada_ticket_status_check"),
        CheckConstraint(text("tip_alarma IN ('avarie','defectiune','reglaj','mentenanta','cerere')"),
                        name="scada_ticket_tip_alarma_check"),
        CheckConstraint(text("prioritate IN ('P1','P2','P3')"),
                        name="scada_ticket_prioritate_check"),
        CheckConstraint(text("transfer_status IN ('requested','accepted','rejected','declined','cancelled')"),
                        name="scada_ticket_transfer_status_check"),
        CheckConstraint(text("reopen_status IN ('pending','approved','rejected')"),
                        name="scada_ticket_reopen_status_check"),
        Index("ix_scada_ticket_owner", "owner_profile_id"),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    ticket_number: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, index=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="NEW", nullable=False)  # ScadaStatus
    location_id: Mapped[str] = mapped_column(String, ForeignKey("scada_location.id"), nullable=False)
    location: Mapped["ScadaLocation"] = relationship("ScadaLocation")
    alert_ref: Mapped[Optional[str]] = mapped_column(String(120))
    tip_alarma: Mapped[str] = mapped_column(String(20), nullable=False)   # ScadaAlertType
    prioritate: Mapped[str] = mapped_column(String(2), nullable=False)    # ScadaPriority
    created_by_profile_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("scada_profile.id", ondelete="SET NULL"))
    created_by_user_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"))
    created_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    assigned_profile_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("scada_profile.id", ondelete="SET NULL"))
    sla_preluare_due: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sla_rezolvare_due: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    acknowledged_by: Mapped[Optional[str]] = mapped_column(String, ForeignKey("scada_profile.id", ondelete="SET NULL"))
    overdue_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    first_response_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    handover_from_profile_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("scada_profile.id", ondelete="SET NULL"))
    minute_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    resolution_report: Mapped[Optional[str]] = mapped_column(Text)
    transfer_to: Mapped[Optional[str]] = mapped_column(String, ForeignKey("scada_profile.id", ondelete="SET NULL"))
    transfer_status: Mapped[Optional[str]] = mapped_column(String(20))
    # TASK 4 (Faza 4.5): transfer în 2 pași (request → accept/decline) —
    # migration 0077_scada_transfer_approval.sql. transfer_to = ținta cererii.
    transfer_requested_by_profile_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("scada_profile.id", ondelete="SET NULL"))
    transfer_requested_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    transfer_decline_message: Mapped[Optional[str]] = mapped_column(Text)
    # Istoric transfer: [{action: requested|accepted|declined|cancelled|direct,
    # by_profile_id, to_profile_id, at, message?}] — adăugat la fiecare pas.
    transfer_history: Mapped[list] = mapped_column(JSONB, nullable=False, server_default=text("'[]'::jsonb"), default=list)
    reopen_requested_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    reopen_request_text: Mapped[Optional[str]] = mapped_column(Text)
    reopen_requested_by: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"))
    reopen_status: Mapped[Optional[str]] = mapped_column(String(20))
    closed_by_profile_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("scada_profile.id", ondelete="SET NULL"))
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    time_to_acknowledge_sec: Mapped[Optional[int]] = mapped_column(Integer)
    time_to_resolve_sec: Mapped[Optional[int]] = mapped_column(Integer)
    # TASK 3 (Faza 4.5): închidere „cu aprobare" în 2 pași — cererea asignatului,
    # decizia deschizătorului (migration 0076_scada_close_approval.sql).
    close_status: Mapped[Optional[str]] = mapped_column(String(32))  # 'requested' | None
    close_requested_report: Mapped[Optional[str]] = mapped_column(Text)
    close_requested_by_profile_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("scada_profile.id", ondelete="SET NULL"))
    close_requested_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    close_request_prev_status: Mapped[Optional[str]] = mapped_column(String(32))
    close_decline_message: Mapped[Optional[str]] = mapped_column(Text)
    # P3 (ajustări UX): deținătorul curent (null = creatorul) și urma ultimului
    # transfer acceptat — migration 0079_scada_ticket_owner.sql.
    owner_profile_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("scada_profile.id", ondelete="SET NULL"))
    transferred_from_profile_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("scada_profile.id", ondelete="SET NULL"))
    transferred_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    creator_profile: Mapped[Optional["ScadaProfile"]] = relationship("ScadaProfile", foreign_keys=[created_by_profile_id])
    assigned_profile: Mapped[Optional["ScadaProfile"]] = relationship("ScadaProfile", foreign_keys=[assigned_profile_id])
    comments: Mapped[List["ScadaComment"]] = relationship("ScadaComment", back_populates="scada_ticket", cascade="all, delete-orphan")
    attachments: Mapped[List["ScadaAttachment"]] = relationship("ScadaAttachment", back_populates="scada_ticket", cascade="all, delete-orphan")

class ScadaComment(Base):
    __tablename__ = "scada_comments"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    scada_ticket_id: Mapped[str] = mapped_column(String, ForeignKey("scada_ticket.id", ondelete="CASCADE"), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    author_user_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"))
    author_profile_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("scada_profile.id", ondelete="SET NULL"))
    author_role: Mapped[str] = mapped_column(String(20), nullable=False)
    first_response: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # UX 2026-10-14 (model Comment AquaKeys/tichete mari): lista JSON de
    # atașamente {id, file_name, url, size, mime} per comentariu — fișierele
    # încărcate odată cu mesajul apar cu chip PE comentariu (preview blob).
    attachments: Mapped[Optional[list]] = mapped_column(JSON, default=list)
    created_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    scada_ticket: Mapped["ScadaTicket"] = relationship("ScadaTicket", back_populates="comments")

class ScadaAttachment(Base):
    __tablename__ = "scada_attachments"
    __table_args__ = (
        CheckConstraint(text("visibility IN ('all','sef','admin')"),
                        name="scada_attachments_visibility_check"),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    scada_ticket_id: Mapped[str] = mapped_column(String, ForeignKey("scada_ticket.id", ondelete="CASCADE"), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    # Migrația 0092: 50 → 100 — MIME-urile Office depășesc 50 chars
    # (StringDataRightTruncationError → 500 pe upload; AquaKeys folosește 100).
    file_type: Mapped[Optional[str]] = mapped_column(String(100))
    file_size: Mapped[Optional[int]] = mapped_column(Integer)
    uploaded_by: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"))
    visibility: Mapped[str] = mapped_column(String(10), default="all", nullable=False)  # all|sef|admin
    # Faza 6 amendament: ESCALADARE spre tert — documentele bifate de agent
    # („Vizibilitate Doc", ca la tichetele mari) ajung la tertul escaladat.
    visible_to_vendor: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False,
                                                    server_default="false")
    created_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    scada_ticket: Mapped["ScadaTicket"] = relationship("ScadaTicket", back_populates="attachments")

class ScadaTicketRead(Base):
    """Citire tichet SCADA per profil (stil WhatsApp — TASK 2, Faza 4.5).

    Un rând per (tichet, profil) — prima deschidere a detaliilor (`GET
    /api/scada/tickets/{id}`) inserează citirea pentru profilul care citește,
    DOAR pentru profiluri cu vizibilitate pe tichet (creator + assigned +
    sefi_scada ai locației). Separat de acknowledge — NU afectează SLA-ul.
    """
    __tablename__ = "scada_ticket_reads"
    __table_args__ = (
        UniqueConstraint("ticket_id", "profile_id", name="uq_scada_ticket_reads"),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    ticket_id: Mapped[str] = mapped_column(String, ForeignKey("scada_ticket.id", ondelete="CASCADE"), nullable=False)
    profile_id: Mapped[str] = mapped_column(String, ForeignKey("scada_profile.id", ondelete="CASCADE"), nullable=False)
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ticket: Mapped["ScadaTicket"] = relationship("ScadaTicket")
    profile: Mapped["ScadaProfile"] = relationship("ScadaProfile")

class ScadaTicketHistory(Base):
    """Istoric per tichet SCADA (P2): un rând per eveniment, scris de
    ScadaDispatchService.record_history — migration 0080_scada_ticket_history.sql.
    `actor_name` e copiat la scriere; `reconstructed` = rând refăcut din backfill."""
    __tablename__ = "scada_ticket_history"
    __table_args__ = (
        Index("ix_scada_ticket_history_ticket_at", "ticket_id", "at"),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    ticket_id: Mapped[str] = mapped_column(String, ForeignKey("scada_ticket.id", ondelete="CASCADE"), nullable=False)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    event: Mapped[str] = mapped_column(String(40), nullable=False)
    from_status: Mapped[Optional[str]] = mapped_column(String(32))
    to_status: Mapped[Optional[str]] = mapped_column(String(32))
    actor_profile_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("scada_profile.id", ondelete="SET NULL"))
    actor_name: Mapped[Optional[str]] = mapped_column(Text)
    note: Mapped[Optional[str]] = mapped_column(Text)
    reconstructed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"), nullable=False)

class ScadaTicketCC(Base):
    """CC pe tichet SCADA (Faza 7): profil în copie — read-only, istoric
    complet de la deschidere; NU are acces la apeluri/factură (izolare SEC-1).
    unique (ticket, profile) — migrația 0095."""
    __tablename__ = "scada_ticket_cc"
    __table_args__ = (
        Index("ix_scada_ticket_cc_ticket", "scada_ticket_id"),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    scada_ticket_id: Mapped[str] = mapped_column(
        String, ForeignKey("scada_ticket.id", ondelete="CASCADE"), nullable=False)
    profile_id: Mapped[str] = mapped_column(
        String, ForeignKey("scada_profile.id", ondelete="CASCADE"), nullable=False)
    added_by: Mapped[Optional[str]] = mapped_column(
        String, ForeignKey("scada_profile.id", ondelete="SET NULL"))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

class ScadaResolutionReport(Base):
    """Raport de rezolvare încărcat de TERȚ după deviz aprobat (Faza 7, migrația
    0095). Status: awaiting_decision → approved (→ awaiting_invoice) sau refused
    (+ motiv obligatoriu; terțul re-încarcă). Un singul raport ACTIV per delegare
    (partial unique în DB)."""
    __tablename__ = "scada_resolution_reports"
    __table_args__ = (
        CheckConstraint(
            text("status IN ('awaiting_decision','approved','refused')"),
            name="scada_resolution_reports_status_check"),
        Index("ix_scada_resolution_reports_delegation", "delegation_id"),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    delegation_id: Mapped[str] = mapped_column(
        String, ForeignKey("vendor_tickets.id", ondelete="CASCADE"), nullable=False)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    original_name: Mapped[str] = mapped_column(Text, nullable=False)
    mime: Mapped[str] = mapped_column(String(120), nullable=False)
    note: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="awaiting_decision", nullable=False)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    decided_by: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"))

class ScadaInvoice(Base):
    """Factură încărcată de terț pe delegarea `awaiting_invoice` (Faza 7, migrația
    0095). PDF/imagini (Excel doar ca anexă); amount opțional — avertizare SOFT
    dacă ≠ devizul aprobat. O singură factură per delegare (unique în DB)."""
    __tablename__ = "scada_invoices"
    __table_args__ = (
        Index("ix_scada_invoices_delegation", "delegation_id"),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    delegation_id: Mapped[str] = mapped_column(
        String, ForeignKey("vendor_tickets.id", ondelete="CASCADE"), nullable=False)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    original_name: Mapped[str] = mapped_column(Text, nullable=False)
    mime: Mapped[str] = mapped_column(String(120), nullable=False)
    amount: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    received_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

class ScadaCallFile(Base):
    __tablename__ = "scada_call_files"
    __table_args__ = (
        # Minută corporate AQUATIM: minutes_docx = DOCX-ul editabil al minutei.
        CheckConstraint(text("kind IN ('video','audio','transcript','minutes_pdf','transcript_txt','minutes_docx')"),
                        name="scada_call_files_kind_check"),
        CheckConstraint(text("visibility IN ('all','sef','admin')"),
                        name="scada_call_files_visibility_check"),
        UniqueConstraint("session_id", "kind", name="uq_scada_call_files"),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(String, ForeignKey("call_sessions.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)  # video|audio|transcript|minutes_pdf|transcript_txt|minutes_docx
    path: Mapped[str] = mapped_column(String(500), nullable=False)
    visibility: Mapped[str] = mapped_column(String(10), default="all", nullable=False)
    created_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class ScadaKpiTarget(Base):
    __tablename__ = "scada_kpi_targets"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    profile_id: Mapped[str] = mapped_column(String, ForeignKey("scada_profile.id", ondelete="CASCADE"), nullable=False, unique=True)
    target_response_sec: Mapped[int] = mapped_column(Integer, default=900, nullable=False)
    target_resolution_sec: Mapped[int] = mapped_column(Integer, default=86400, nullable=False)
    max_open_tickets: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    schedule_note: Mapped[Optional[str]] = mapped_column(String(300))
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    set_by: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class ScadaCallSettings(Base):
    """Singleton (id='default') — mod înregistrare + SLA P1/P2/P3 configurabil + retenții."""
    __tablename__ = "scada_call_settings"
    __table_args__ = (
        CheckConstraint(text("recording_mode IN ('required_all','optional')"),
                        name="scada_call_settings_recording_mode_check"),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True, default="default",
                                    server_default=text("'default'"))
    recording_mode: Mapped[str] = mapped_column(String(20), default="required_all", nullable=False,
                                                server_default=text("'required_all'"))
    sla_p1_preluare_min: Mapped[int] = mapped_column(Integer, default=15, nullable=False,
                                                     server_default=text("15"))
    sla_p2_preluare_min: Mapped[int] = mapped_column(Integer, default=60, nullable=False,
                                                     server_default=text("60"))
    sla_p3_preluare_min: Mapped[int] = mapped_column(Integer, default=240, nullable=False,
                                                     server_default=text("240"))
    sla_p1_rezolvare_h: Mapped[int] = mapped_column(Integer, default=24, nullable=False,
                                                    server_default=text("24"))
    sla_p2_rezolvare_h: Mapped[int] = mapped_column(Integer, default=48, nullable=False,
                                                    server_default=text("48"))
    sla_p3_rezolvare_h: Mapped[int] = mapped_column(Integer, default=120, nullable=False,
                                                    server_default=text("120"))
    retention_days: Mapped[int] = mapped_column(Integer, default=90, nullable=False,
                                                server_default=text("90"))
    retention_minutes_days: Mapped[int] = mapped_column(Integer, default=365, nullable=False,
                                                        server_default=text("365"))
    minutes_model: Mapped[Optional[str]] = mapped_column(String(120))
    # P-minută: template PDF (header+footer) încărcat din Admin SCADA → Setări;
    # fișierul trăiește pe root-ul privat SCADA (services/scada_storage.py),
    # DB-ul ține calea relativă + pagini + cine a încărcat (migration 0082) +
    # propriul timestamp al încărcării (F5 — updated_at e mutat de orice PATCH
    # pe setări; migration 0084).
    minutes_template_path: Mapped[Optional[str]] = mapped_column(Text)
    minutes_template_pages: Mapped[Optional[int]] = mapped_column(Integer)
    minutes_template_id: Mapped[Optional[str]] = mapped_column(String(64), ForeignKey("users.id", ondelete="SET NULL"))
    minutes_template_uploaded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    # Navbar SCADA (decizie Casian 2026-10-09): logo propriu al modulului,
    # încărcat în Admin SCADA → Setări (NU logo-ul global al portalului);
    # fișier public sub backend/uploads/scada/ (branding, `<img>` fără JWT),
    # cale relativă + uploader + timestamp propriu (de câmpurile template-ului).
    module_logo_path: Mapped[Optional[str]] = mapped_column(Text)
    module_logo_id: Mapped[Optional[str]] = mapped_column(String(64), ForeignKey("users.id", ondelete="SET NULL"))
    module_logo_uploaded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    updated_by: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class ScadaBackupSettings(Base):
    __tablename__ = "scada_backup_settings"
    __table_args__ = (
        CheckConstraint(text("protocol IN ('sftp','smb','rsync','webdav')"),
                        name="scada_backup_settings_protocol_check"),
        CheckConstraint(text("trigger IN ('ticket_close','call_end','nightly')"),
                        name="scada_backup_settings_trigger_check"),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True, default="default",
                                    server_default=text("'default'"))
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False,
                                          server_default=text("false"))
    host: Mapped[Optional[str]] = mapped_column(String(255))
    protocol: Mapped[str] = mapped_column(String(10), default="sftp", nullable=False,
                                          server_default=text("'sftp'"))
    port: Mapped[int] = mapped_column(Integer, default=22, nullable=False,
                                      server_default=text("22"))
    path: Mapped[Optional[str]] = mapped_column(String(500))
    user: Mapped[Optional[str]] = mapped_column(String(120))
    secret: Mapped[Optional[str]] = mapped_column(String(1000))  # criptat Fernet — niciodată în răspuns
    trigger: Mapped[str] = mapped_column(String(20), default="ticket_close", nullable=False,
                                         server_default=text("'ticket_close'"))
    retention_days: Mapped[int] = mapped_column(Integer, default=365, nullable=False,
                                                server_default=text("365"))
    last_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_status: Mapped[Optional[str]] = mapped_column(String(20))
    updated_by: Mapped[Optional[str]] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
