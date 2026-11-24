"""Worker dedicat RoCas portal (standalone): consumă joburile din coadă.
Rulare: uvicorn-free, proces propriu:
    cd backend && ../.venv/bin/python -m asyncio --  NU; folosește: python worker.py
    (.venv/bin/python worker.py)
Pipeline real (COLMAP/OpenMVS) rulează în aplicația desktop RoCasScan; aici
pipeline demo marcat scan_demo, la fel ca in-app. Cu Postgres: ROCA_DATABASE_URL=postgresql+asyncpg://...
"""
import asyncio
import os
from datetime import datetime

os.chdir(os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import select
from database import init_db, AsyncSessionLocal
from config import settings
from models import Job
from routers.jobs import DEMO_STAGES, _worker_tasks  # stages + registry
from routers.jobs import start_demo_job  # noqa: F401 (contract)

POLL_SECONDS = 2.0


async def run_to_completion(job_id: str) -> None:
    """Pipeline demo pe job — identic cu runnerul in-app."""
    import shutil
    from pathlib import Path
    from models import UploadSession, Artifact
    async with AsyncSessionLocal() as db:
        job = await db.get(Job, job_id)
        if job is None or job.status != "queued":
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
                    await db.commit()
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
        job.finished_at = datetime.utcnow()
        await db.commit()


async def poll_forever() -> None:
    await init_db()
    print(f"[rocas-worker] pornit; DB={settings.DATABASE_URL.split(':///')[0]}")
    while True:
        try:
            async with AsyncSessionLocal() as db:
                job = (await db.execute(
                    select(Job).where(Job.status == "queued")
                    .order_by(Job.created_date).limit(1))).scalars().first()
            if job is not None:
                await run_to_completion(job.id)
        except Exception as e:
            print(f"[rocas-worker] err: {e}")
        await asyncio.sleep(POLL_SECONDS)


if __name__ == "__main__":
    asyncio.run(poll_forever())
