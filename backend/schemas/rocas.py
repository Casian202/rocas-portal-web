"""Scheme Pydantic RoCas portal (contract docs/CERINTE-ROCAS-PORTAL.md)."""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field, field_validator


class RegisterIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    created_date: datetime
    model_config = {"from_attributes": True}


class QuotaOut(BaseModel):
    used_bytes: int
    limit_bytes: int


class MeOut(BaseModel):
    user: UserOut
    quota: QuotaOut


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: Optional[str] = None
    llm_mode: str = Field(default="off", pattern="^(off|local|cloud)$")
    llm_model: Optional[str] = Field(default=None, max_length=160)


class ProjectPatch(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    description: Optional[str] = None
    llm_mode: Optional[str] = Field(default=None, pattern="^(off|local|cloud)$")
    llm_model: Optional[str] = Field(default=None, max_length=160)
    is_public: Optional[bool] = None


class ProjectOut(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    llm_mode: str
    llm_model: Optional[str] = None
    is_public: bool = False
    created_date: datetime

    @field_validator('is_public', mode='before')
    @classmethod
    def _bool_or_false(cls, v):
        if isinstance(v, memoryview):
            v = bytes(v)
        if v is None or v == b'\x00':
            return False
        if v == b'\x01':
            return True
        return bool(v) if not isinstance(v, (dict, list)) else False
    uploads_count: int = 0
    jobs_count: int = 0
    model_config = {"from_attributes": True}


class UploadInitIn(BaseModel):
    filename: str = Field(min_length=1, max_length=260)
    size_bytes: int = Field(gt=0)
    sha256: Optional[str] = None


class ChunkInfo(BaseModel):
    number: int
    received: bool


class UploadOut(BaseModel):
    id: str
    project_id: str
    filename: str
    size_bytes: int
    chunk_size: int
    received_bytes: int
    status: str
    missing_chunks: List[int] = []
    model_config = {"from_attributes": True}


class JobOut(BaseModel):
    id: str
    project_id: str
    kind: str
    queue: str
    status: str
    stage: str
    stage_index: int
    progress: int
    cancel_requested: bool
    created_date: datetime
    finished_at: Optional[datetime] = None
    model_config = {"from_attributes": True}


class ArtifactOut(BaseModel):
    id: str
    project_id: str
    kind: str
    name: str
    format: str
    size_bytes: int
    created_date: datetime
    model_config = {"from_attributes": True}


class DeviceIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    platform: str = Field(default="desktop", pattern="^(desktop|ios|android)$")


class DeviceOut(BaseModel):
    id: str
    name: str
    platform: str
    status: str
    last_seen: Optional[datetime] = None
    model_config = {"from_attributes": True}


class CopilotChatIn(BaseModel):
    prompt: str = Field(min_length=2, max_length=1000)


class RecipeStep(BaseModel):
    tool: str
    params: dict = {}


class Recipe(BaseModel):
    name: str
    steps: List[RecipeStep]
    notes: str = ""


class CopilotChatOut(BaseModel):
    message_id: str
    content: str
    recipe: Optional[Recipe] = None
    source: str  # demo|llm
    llm_mode: str
