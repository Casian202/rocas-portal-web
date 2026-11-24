"""Scanare web (cerință owner): poze automate din cameră (cu ghidare pe client) + video.
Cadrele intră ca artefacte kind='frame'; batch-ul pornește un job demo. Video = upload
fișier (extragerea de cadre se face pe client în browser, fără ffmpeg)."""
import base64
import hashlib
import uuid
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db
from config import settings
from models import User, Project, CaptureBatch, Artifact
from security import get_current_user
from schemas.rocas import JobOut
from routers.jobs import start_demo_job

router = APIRouter(prefix="/api/rocas/capture", tags=["rocas-capture"])

MAX_FRAMES = 36
MAX_FRAME_BYTES = 400 * 1024  # ~400 KB per cadru JPEG


class CaptureBatchIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    kind: str = Field(pattern="^(auto|video)$")
    frames_b64: list[str] = Field(min_length=1, max_length=MAX_FRAMES)


async def _own_project(db: AsyncSession, project_id: str, user: User) -> Project:
    project = (await db.execute(select(Project).where(
        Project.id == project_id, Project.owner_id == user.id))).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Proiect inexistent")
    return project


@router.post("/{project_id}/batch", status_code=201)
async def save_capture_batch(project_id: str, body: CaptureBatchIn,
                             user: User = Depends(get_current_user),
                             db: AsyncSession = Depends(get_db)):
    await _own_project(db, project_id, user)
    if len(body.frames_b64) > MAX_FRAMES:
        raise HTTPException(status_code=413, detail=f"Maxim {MAX_FRAMES} cadre")
    out_dir = Path(settings.STORAGE_DIR) / f"batch_{uuid.uuid4().hex[:10]}"
    out_dir.mkdir(parents=True, exist_ok=True)
    batch = CaptureBatch(project_id=project_id, user_id=user.id, kind=body.kind,
                         name=body.name, frame_count=0)
    db.add(batch)
    await db.flush()
    names = []
    for i, b64 in enumerate(body.frames_b64):
        try:
            raw = base64.b64decode(b64, validate=False)
        except Exception:
            raise HTTPException(status_code=400, detail=f"Cadru {i}: base64 invalid")
        if not raw or len(raw) > MAX_FRAME_BYTES:
            raise HTTPException(status_code=413, detail=f"Cadru {i}: prea mare")
        rel = f"{out_dir.name}/frame_{i:03d}.jpg"
        Path(settings.STORAGE_DIR, rel).write_bytes(raw)
        digest = hashlib.sha256(raw).hexdigest()
        artifact = Artifact(project_id=project_id, batch_id=batch.id, kind="frame",
                            name=f"frame_{i:03d}.jpg", format="jpg", size_bytes=len(raw),
                            sha256=digest, path=rel)
        db.add(artifact)
        names.append(rel)
    batch.frame_count = len(names)
    await db.commit()
    await db.refresh(batch)
    job = await start_demo_job(db, project_id, queue="default", batch_id=batch.id,
                               name=batch.name)
    return {"batch": {"id": batch.id, "name": batch.name, "kind": batch.kind,
                      "frame_count": batch.frame_count},
            "artifacts": len(names),
            "job": JobOut.model_validate(job).model_dump()}
