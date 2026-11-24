"""R3/ADR-2: upload capture chunked 8 MB cu resume; quota; finalize → artefact + job demo (R4)."""
import hashlib
import shutil
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db
from config import settings
from models import User, Project, UploadSession, UploadChunk, Job, Artifact
from security import get_current_user
from schemas.rocas import UploadInitIn, UploadOut, JobOut
from routers.jobs import start_demo_job  # worker R4

router = APIRouter(prefix="/api/rocas/upload", tags=["rocas-upload"])

_FORMATS = {".stl": "stl", ".obj": "obj", ".glb": "glb", ".ply": "ply", ".mp4": "mp4", ".webm": "webm"}


async def _own_project(db: AsyncSession, project_id: str, user: User) -> Project:
    result = await db.execute(select(Project).where(Project.id == project_id,
                                                    Project.owner_id == user.id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Proiect inexistent")
    return project


async def _quota_used(db: AsyncSession, user_id: str) -> int:
    from sqlalchemy import func
    art = (await db.execute(
        select(func.coalesce(func.sum(Artifact.size_bytes), 0))
        .join(Project, Project.id == Artifact.project_id)
        .where(Project.owner_id == user_id))).scalar_one()
    ses = (await db.execute(
        select(func.coalesce(func.sum(UploadSession.received_bytes), 0))
        .join(Project, Project.id == UploadSession.project_id)
        .where(Project.owner_id == user_id,
               UploadSession.status == "uploading"))).scalar_one()
    return int(art) + int(ses)


async def _chunks(db: AsyncSession, session_id: str) -> list[UploadChunk]:
    rows = await db.execute(
        select(UploadChunk).where(UploadChunk.session_id == session_id)
        .order_by(UploadChunk.number))
    return list(rows.scalars().all())


def _to_out(session: UploadSession, chunks: list[UploadChunk]) -> dict:
    data = UploadOut.model_validate(session).model_dump()
    data["missing_chunks"] = sorted(c.number for c in chunks if not c.received)
    return data


def _session_dir(session_id: str) -> Path:
    d = Path(settings.STORAGE_DIR) / session_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def _expected_chunk_size(session: UploadSession, number: int, n_chunks: int) -> int:
    """Dimensiunea exactă a chunk-ului `number` (ultimul este restul)."""
    leftovers = session.size_bytes - number * session.chunk_size
    return min(session.chunk_size, leftovers)


@router.post("/{project_id}/init", response_model=UploadOut, status_code=201)
async def init_upload(project_id: str, body: UploadInitIn,
                      user: User = Depends(get_current_user),
                      db: AsyncSession = Depends(get_db)):
    await _own_project(db, project_id, user)
    if body.size_bytes > settings.MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="Fișier peste plafonul per fișier")
    used = await _quota_used(db, user.id)
    if used + body.size_bytes > settings.QUOTA_BYTES:
        raise HTTPException(status_code=413, detail="Quota utilizator depășită")
    ext = Path(body.filename).suffix.lower()
    if ext not in _FORMATS:
        raise HTTPException(status_code=415, detail="Format nesuportat (stl, obj, glb, ply, mp4, webm)")
    n_chunks = max(1, (body.size_bytes + settings.UPLOAD_CHUNK_SIZE - 1) // settings.UPLOAD_CHUNK_SIZE)
    session = UploadSession(project_id=project_id, user_id=user.id,
                            filename=body.filename, size_bytes=body.size_bytes,
                            sha256=body.sha256, chunk_size=settings.UPLOAD_CHUNK_SIZE)
    db.add(session)
    await db.flush()
    db.add_all([UploadChunk(session_id=session.id, number=i) for i in range(n_chunks)])
    await db.commit()
    await db.refresh(session)
    return _to_out(session, await _chunks(db, session.id))


@router.get("/{upload_id}", response_model=UploadOut)
async def resume_status(upload_id: str, user: User = Depends(get_current_user),
                        db: AsyncSession = Depends(get_db)):
    session = (await db.execute(select(UploadSession).where(
        UploadSession.id == upload_id, UploadSession.user_id == user.id))).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Sesiune de upload inexistentă")
    return _to_out(session, await _chunks(db, session.id))


@router.put("/{upload_id}/chunks/{number}", status_code=200)
async def put_chunk(upload_id: str, number: int, request: Request,
                    user: User = Depends(get_current_user),
                    db: AsyncSession = Depends(get_db)):
    """Corpul cererii = bytes chunk-ului (application/octet-stream). Idempotent la re-trimitere."""
    session = (await db.execute(select(UploadSession).where(
        UploadSession.id == upload_id, UploadSession.user_id == user.id))).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Sesiune de upload inexistentă")
    if session.status != "uploading":
        raise HTTPException(status_code=409, detail="Sesiunea nu mai este activă")
    chunks = await _chunks(db, session.id)
    chunk = next((c for c in chunks if c.number == number), None)
    if chunk is None:
        raise HTTPException(status_code=404, detail="Număr de chunk invalid")
    if chunk.received:  # idempotent
        return {"received": chunk.number, "size_bytes": chunk.size_bytes, "duplicate": True}
    body = await request.body()
    if len(body) != _expected_chunk_size(session, number, len(chunks)):
        raise HTTPException(status_code=400,
                            detail=f"Dimensiune chunk incorectă (așteptat {_expected_chunk_size(session, number, len(chunks))})")
    p = _session_dir(session.id) / f"chunk_{number:05d}.part"
    p.write_bytes(body)
    chunk.received = True
    chunk.size_bytes = len(body)
    chunk.sha256 = hashlib.sha256(body).hexdigest()
    session.received_bytes = sum(c.size_bytes for c in chunks if c.received or c.number == number)
    await db.commit()
    return {"received": chunk.number, "size_bytes": chunk.size_bytes, "duplicate": False}


@router.post("/{upload_id}/finalize", status_code=201)
async def finalize_upload(upload_id: str, user: User = Depends(get_current_user),
                          db: AsyncSession = Depends(get_db)):
    """Asamblare + sha256 + artefact capture + job demo auto-pornit (R4)."""
    session = (await db.execute(select(UploadSession).where(
        UploadSession.id == upload_id, UploadSession.user_id == user.id))).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Sesiune de upload inexistentă")
    if session.status != "uploading":
        raise HTTPException(status_code=409, detail="Sesiune deja finalizată sau anulată")
    chunks = await _chunks(db, session.id)
    missing = [c.number for c in chunks if not c.received]
    if missing:
        return _to_out(session, chunks)  # client continuă resume-ul
    fmt = _FORMATS.get(Path(session.filename).suffix.lower(), "stl")
    final_rel = f"{session.id}/final.{fmt}"
    final_path = Path(settings.STORAGE_DIR) / final_rel
    h = hashlib.sha256()
    with open(final_path, "wb") as out:
        for c in sorted(chunks, key=lambda x: x.number):
            p = _session_dir(session.id) / f"chunk_{c.number:05d}.part"
            with open(p, "rb") as f:
                while True:
                    b = f.read(1 << 20)
                    if not b:
                        break
                    h.update(b)
                    out.write(b)
    digest = h.hexdigest()
    if session.sha256 and session.sha256.lower() != digest:
        final_path.unlink(missing_ok=True)
        raise HTTPException(status_code=409, detail="SHA-256 discrepanță între client și server")
    session.final_path = final_rel
    session.status = "finalized"
    artifact = Artifact(project_id=session.project_id, upload_id=session.id,
                        kind="capture", name=session.filename, format=fmt,
                        size_bytes=final_path.stat().st_size, sha256=digest,
                        path=final_rel)
    db.add(artifact)
    await db.commit()
    await db.refresh(artifact)
    job = await start_demo_job(db, session.project_id, upload_id=session.id, queue="default")
    # curățenie: chunk-uri part consumate (finalul rămâne)
    for c in chunks:
        (_session_dir(session.id) / f"chunk_{c.number:05d}.part").unlink(missing_ok=True)
    return {"upload_id": session.id,
            "artifact": {"id": artifact.id, "name": artifact.name, "format": fmt,
                         "size_bytes": artifact.size_bytes, "sha256": digest},
            "job": JobOut.model_validate(job).model_dump()}


@router.get("/{project_id}/sessions", response_model=list[UploadOut])
async def list_sessions(project_id: str, user: User = Depends(get_current_user),
                        db: AsyncSession = Depends(get_db)):
    """Istoric sesiuni de upload pe proiect (R3)."""
    await _own_project(db, project_id, user)
    rows = (await db.execute(select(UploadSession).where(UploadSession.project_id == project_id)
                             .order_by(UploadSession.created_date.desc())
                             .limit(100))).scalars().all()
    out = []
    for s in rows:
        chunks = await _chunks(db, s.id)
        data = UploadOut.model_validate(s).model_dump()
        data["missing_chunks"] = sorted(c.number for c in chunks if not c.received)
        out.append(data)
    return out


@router.post("/{upload_id}/cancel", status_code=204)
async def cancel_upload(upload_id: str, user: User = Depends(get_current_user),
                        db: AsyncSession = Depends(get_db)):
    session = (await db.execute(select(UploadSession).where(
        UploadSession.id == upload_id, UploadSession.user_id == user.id))).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Sesiune de upload inexistentă")
    session.status = "cancelled"
    await db.commit()
