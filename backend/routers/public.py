"""Vitrină publică: proiectele marcate is_public=True + descărcare publică artefacte."""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db
from config import settings
from models import Project, Artifact, User

router = APIRouter(prefix="/api/rocas/public", tags=["rocas-public"])


@router.get("/vitrina")
async def vitrina(db=Depends(get_db)):
    projects = (await db.execute(
        select(Project, User).join(User, User.id == Project.owner_id)
        .where(Project.is_public == True)  # noqa: E712
        .order_by(Project.published_date.desc()).limit(60))).all()
    out = []
    for project, owner in projects:
        art = (await db.execute(select(Artifact).where(Artifact.project_id == project.id,
                                                       Artifact.kind.in_(["capture", "mesh"]))
                                .order_by(Artifact.created_date.desc()).limit(1))).scalar_one_or_none()
        item = {"project_id": project.id, "name": project.name,
                "description": project.description, "owner": owner.full_name,
                "published_date": project.published_date.isoformat() if project.published_date else None}
        if art is not None:
            item["artifact"] = {"id": art.id, "name": art.name, "kind": art.kind,
                                "format": art.format, "download_url":
                                f"/api/rocas/public/artifact/{art.id}/download"}
        out.append(item)
    return out


@router.get("/artifact/{artifact_id}/download")
async def public_download(artifact_id: str, db=Depends(get_db)):
    row = (await db.execute(select(Artifact, Project)
        .join(Project, Project.id == Artifact.project_id)
        .where(Artifact.id == artifact_id, Project.is_public == True))).first()  # noqa: E712
    if not row:
        raise HTTPException(status_code=404, detail="Artefact public inexistent")
    artifact = row[0]
    if artifact.kind not in ("capture", "mesh", "frame"):
        raise HTTPException(status_code=404, detail="Artefactul nu e de tip public")
    path = settings.STORAGE_DIR + "/" + artifact.path
    import mimetypes
    mt = mimetypes.guess_type(artifact.name)[0] or "application/octet-stream"
    return FileResponse(path, media_type=mt, filename=artifact.name)
