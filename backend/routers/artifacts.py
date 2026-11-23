"""R6/ADR-3: artefacte listare + descărcare presigned-like (local, autentificat)."""
import mimetypes
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from database import get_db
from config import settings
from models import User, Project, Artifact
from security import get_current_user
from schemas.rocas import ArtifactOut

router = APIRouter(prefix="/api/rocas", tags=["rocas-artifacts"])


@router.get("/projects/{project_id}/artifacts", response_model=list[ArtifactOut])
async def list_artifacts(project_id: str, user: User = Depends(get_current_user),
                         db=Depends(get_db)):
    project = (await db.execute(select(Project).where(
        Project.id == project_id, Project.owner_id == user.id))).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Proiect inexistent")
    rows = (await db.execute(select(Artifact).where(Artifact.project_id == project_id)
                             .order_by(Artifact.created_date.desc()))).scalars().all()
    return rows


@router.get("/artifacts/{artifact_id}/download")
async def download_artifact(artifact_id: str, user: User = Depends(get_current_user),
                            db=Depends(get_db)):
    row = (await db.execute(
        select(Artifact, Project)
        .join(Project, Project.id == Artifact.project_id)
        .where(Artifact.id == artifact_id, Project.owner_id == user.id))).first()
    if not row:
        raise HTTPException(status_code=404, detail="Artefact inexistent")
    artifact = row[0]
    path = Path(settings.STORAGE_DIR) / artifact.path
    if not path.is_file():
        raise HTTPException(status_code=410, detail="Fișier indisponibil local")
    mt = mimetypes.guess_type(artifact.name)[0] or "application/octet-stream"
    return FileResponse(path, media_type=mt, filename=artifact.name)
