"""Modele RoCasScan Web Portal — clean, fără boilerplate ITSM din scaffold.

Contract: docs/CERINTE-ROCAS-PORTAL.md (R1..R8). SQLite demo + Postgres compat.
"""
from datetime import datetime
from typing import Optional, List
from sqlalchemy import (String, Integer, BigInteger, DateTime, Boolean, ForeignKey,
                        Text, JSON)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base
import uuid
import enum


class QueueKind(str, enum.Enum):
    """Cozi ADR-3 (D2): hi / default / bulk."""
    hi = "hi"
    default = "default"
    bulk = "bulk"


class LlmMode(str, enum.Enum):
    """D5: toggle LLM per proiect."""
    off = "off"
    local = "local"    # strict local, fără cloud
    cloud = "cloud"    # permis cloud (OpenAI-compat configurat)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    email: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String, nullable=False)
    role: Mapped[str] = mapped_column(String, default="user")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    password_hash: Mapped[Optional[str]] = mapped_column(String, nullable=True)


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    owner_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    llm_mode: Mapped[str] = mapped_column(String, default=LlmMode.off.value)  # D5
    llm_model: Mapped[Optional[str]] = mapped_column(String, nullable=True)  # model ales (Ollama local sau cloud)
    is_public: Mapped[bool] = mapped_column(Boolean, default=False)  # vitrină publică
    published_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    scene: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)  # scena SolidCraft (web demo)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_date: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    uploads: Mapped[List["UploadSession"]] = relationship(backref="project", cascade="all, delete-orphan")
    jobs: Mapped[List["Job"]] = relationship(backref="project", cascade="all, delete-orphan")
    artifacts: Mapped[List["Artifact"]] = relationship(backref="project", cascade="all, delete-orphan")
    copilot_messages: Mapped[List["CopilotMessage"]] = relationship(backref="project", cascade="all, delete-orphan")


class UploadSession(Base):
    """R3/ADR-2: sesiune upload chunked 8 MB cu resume."""
    __tablename__ = "upload_sessions"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String, nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    chunk_size: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String, default="uploading")  # uploading|finalized|cancelled
    received_bytes: Mapped[int] = mapped_column(BigInteger, default=0)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    final_path: Mapped[Optional[str]] = mapped_column(String, nullable=True)

    chunks: Mapped[List["UploadChunk"]] = relationship(backref="session", cascade="all, delete-orphan")


class UploadChunk(Base):
    __tablename__ = "upload_chunks"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(String, ForeignKey("upload_sessions.id", ondelete="CASCADE"), index=True)
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    received: Mapped[bool] = mapped_column(Boolean, default=False)
    sha256: Mapped[Optional[str]] = mapped_column(String, nullable=True)


class Job(Base):
    """R4/ADR-3: job procesare; pipeline demo SIMULAT (job.kind='scan_demo')."""
    __tablename__ = "jobs"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    upload_id: Mapped[Optional[str]] = mapped_column(
        String, ForeignKey("upload_sessions.id", ondelete="SET NULL"), nullable=True)
    kind: Mapped[str] = mapped_column(String, default="scan_demo")
    queue: Mapped[str] = mapped_column(String, default=QueueKind.default.value)
    status: Mapped[str] = mapped_column(String, default="queued")  # queued|running|succeeded|failed|cancelled
    stage: Mapped[str] = mapped_column(String, default="inițializare")
    stage_index: Mapped[int] = mapped_column(Integer, default=0)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    batch_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)  # scanare web (poze/video)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class Artifact(Base):
    """R6/ADR-3: artefact stocat (capture sau mesh consolidat)."""
    __tablename__ = "artifacts"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    upload_id: Mapped[Optional[str]] = mapped_column(
        String, ForeignKey("upload_sessions.id", ondelete="SET NULL"), nullable=True)
    job_id: Mapped[Optional[str]] = mapped_column(
        String, ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True)
    kind: Mapped[str] = mapped_column(String, default="capture")  # capture|mesh
    name: Mapped[str] = mapped_column(String, nullable=False)
    format: Mapped[str] = mapped_column(String, default="stl")  # stl|obj|glb|ply
    size_bytes: Mapped[int] = mapped_column(BigInteger, default=0)
    sha256: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    path: Mapped[str] = mapped_column(String, nullable=False)  # relativ la STORAGE_DIR
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    batch_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)  # cadre dintr-o sesiune scanare web


class CopilotMessage(Base):
    """R7/D5: istoric copilot per proiect (user + asistent)."""
    __tablename__ = "copilot_messages"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String)  # user|assistant
    content: Mapped[str] = mapped_column(Text, nullable=False)
    meta: Mapped[dict] = mapped_column(JSON, default=dict)  # {source: demo|llm, recipe: {...}}
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Device(Base):
    """R8/ADR-3: registry dispozitive cu heartbeat/lease."""
    __tablename__ = "devices"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    owner_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    platform: Mapped[str] = mapped_column(String, default="desktop")  # desktop|ios|android
    status: Mapped[str] = mapped_column(String, default="offline")
    last_seen: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    registered_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class CaptureBatch(Base):
    """Scanare web: sesiune de cadre (poze automate din cameră sau frames extrase din video)."""
    __tablename__ = "capture_batches"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String, default="auto")   # auto | video
    name: Mapped[str] = mapped_column(String, nullable=False)
    frame_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String, default="saved")  # saved|processing|done|failed
    created_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AdminSetting(Base):
    """Setări admin (SolidCraft etc.) — JSON per cheie."""
    __tablename__ = "admin_settings"
    key: Mapped[str] = mapped_column(String, primary_key=True)
    value: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
