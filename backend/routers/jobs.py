"""R4/ADR-3: joburi cu pipeline demo SIMULAT + SSE progres + cancel (onest)."""
import asyncio
import shutil
from datetime import datetime
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db, AsyncSessionLocal
from config import settings
from models import User, Project, Job, Artifact, UploadSession
from security import get_current_user
from schemas.rocas import JobOut

router = APIRouter(prefix="/api/rocas", tags=["rocas-jobs"])

# Stages pipeline demo (RoCasScan real: SAM2 → COLMAP → OpenMVS → consolidare).
DEMO_STAGES = [
    ("1/4  Segmentare imagini (SAM2)", 12),
    ("2/4  Aliniere multi-view (COLMAP)", 16),
    ("3/4  Reconstrucție densă (OpenMVS)", 20),
    ("4/4  Consolidare mesh + texturi", 12),
]
_worker_tasks: dict = {}


async def start_demo_job(db: AsyncSession, project_id: str, upload_id=None,
                         batch_id=None, queue: str = "default", name: str = "") -> Job:
    job = Job(project_id=project_id, upload_id=upload_id, batch_id=batch_id,
              kind="scan_demo", queue=queue,
              status="queued", stage="în coadă (demo simulat)")
    db.add(job)
    await db.commit()
    await db.refresh(job)
    # Worker-in-app + worker standalone: standalone (worker.py) preia joburile din coadă;
    # fallback local dacă workerul standalone nu e pornit.
    _spawn_job_worker(str(job.id))
    return job


def _spawn_job_worker(job_id: str) -> None:
    """Worker asyncio independent; demo SIMULAT marcat (job.kind='scan_demo')."""
    task = _worker_tasks.get(job_id)
    if task and not task.done():
        return

    async def runner():
        async with AsyncSessionLocal() as db:
            await asyncio.sleep(0.2)
            job = await db.get(Job, job_id)
            if job is None:
                return
            job.status = "running"
            job.started_at = datetime.utcnow()
            await db.commit()

            total = float(sum(secs for _, secs in DEMO_STAGES)) or 1.0
            elapsed = 0.0
            for idx, (stage, secs) in enumerate(DEMO_STAGES):
                job.stage = stage
                job.stage_index = idx
                await db.commit()
                ticks = max(1, int(float(secs) / settings.JOB_DEMO_TICK_SECONDS))
                for _ in range(ticks):
                    if job.cancel_requested:
                        job.status = "cancelled"
                        job.finished_at = datetime.utcnow()
                        job.stage = f"{stage} (anulat)"
                        await db.commit()
                        _worker_tasks.pop(job_id, None)
                        return
                    await asyncio.sleep(settings.JOB_DEMO_TICK_SECONDS)
                    elapsed += settings.JOB_DEMO_TICK_SECONDS
                    job.progress = min(99, int(100.0 * elapsed / total))
                    await db.commit()
            if job.cancel_requested:
                job.status = "cancelled"
            else:
                job.status = "succeeded"
                job.progress = 100
                # Artefact „mesh consolidat” (demo): copie a capturii validate, etichetat kind=mesh.
                up = await db.get(UploadSession, job.upload_id) if job.upload_id else None
                if up is not None and up.final_path:
                    src = Path(settings.STORAGE_DIR) / up.final_path
                    if src.is_file():
                        mesh_rel = f"{up.id}/mesh_consolidat_demo.{src.suffix.lstrip('.')}"
                        shutil.copy2(src, Path(settings.STORAGE_DIR) / mesh_rel)
                        db.add(Artifact(project_id=job.project_id, upload_id=up.id,
                                        job_id=job.id, kind="mesh",
                                        name=f"mesh_consolidat_demo_{Path(up.filename).stem}.{src.suffix.lstrip('.')}",
                                        format=src.suffix.lstrip('.'),
                                        size_bytes=src.stat().st_size, sha256=up.sha256,
                                        path=mesh_rel))
            job.finished_at = datetime.utcnow()
            await db.commit()
            _worker_tasks.pop(job_id, None)

    try:
        _worker_tasks[job_id] = asyncio.get_event_loop().create_task(runner())
    except RuntimeError:
        pass  # fără loop activ (rare la demo)


@router.get("/projects/{project_id}/jobs", response_model=list[JobOut])
async def list_jobs(project_id: str, user: User = Depends(get_current_user),
                    db: AsyncSession = Depends(get_db)):
    project = (await db.execute(select(Project).where(
        Project.id == project_id, Project.owner_id == user.id))).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Proiect inexistent")
    rows = (await db.execute(select(Job).where(Job.project_id == project_id)
                             .order_by(Job.created_date.desc()))).scalars().all()
    return rows


@router.get("/jobs/{job_id}", response_model=JobOut)
async def get_job(job_id: str, user: User = Depends(get_current_user),
                  db: AsyncSession = Depends(get_db)):
    return await _own_job(db, job_id, user)


@router.post("/jobs/{job_id}/cancel", response_model=JobOut)
async def cancel_job(job_id: str, user: User = Depends(get_current_user),
                     db: AsyncSession = Depends(get_db)):
    job = await _own_job(db, job_id, user)
    if job.status in ("queued", "running"):
        job.cancel_requested = True  # onest: workerul oprește la următorul tick
        await db.commit()
        await db.refresh(job)
    return job


@router.get("/jobs/{job_id}/progress")
async def job_progress(job_id: str, user: User = Depends(get_current_user),
                       db: AsyncSession = Depends(get_db)):
    """SSE: evenimente JSON {status, stage, progress} până la stare finală (ADR-3 subset demo)."""
    await _own_job(db, job_id, user)

    async def gen():
        import json
        last = None
        for _ in range(1500):  # plafon sigur: ~25 min la 1s/tick
            job = await db.get(Job, job_id)
            if job is None:
                break
            payload = {"job_id": job.id, "status": job.status, "stage": job.stage,
                       "progress": job.progress, "cancel_requested": job.cancel_requested}
            if payload != last:
                yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
                last = payload
            if job.status in ("succeeded", "failed", "cancelled"):
                break
            try:
                await asyncio.sleep(settings.JOB_DEMO_TICK_SECONDS)
            except asyncio.CancelledError:
                break

    return StreamingResponse(gen(), media_type="text/event-stream")


async def _own_job(db: AsyncSession, job_id: str, user: User) -> Job:
    result = await db.execute(
        select(Job).join(Project, Project.id == Job.project_id)
        .where(Job.id == job_id, Project.owner_id == user.id))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job inexistent")
    return job
