"""RoCasScan Web Portal — FastAPI entry (baza aris-generator-web, proiect rocas-portal).

Contract cerințe: docs/CERINTE-ROCAS-PORTAL.md (R1..R9).
"""
import logging
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from config import settings
from database import init_db
from routers import auth, projects, uploads, jobs, artifacts, devices, copilot, llm_models, capture, admin, public, solidcraft

logging.basicConfig(level=logging.INFO if settings.DEBUG is False else logging.DEBUG)
logger = logging.getLogger("rocas-main")

app = FastAPI(title="RoCasScan Web Portal API", version="0.1.0")

app.add_middleware(CORSMiddleware,
                   allow_origins=settings.CORS_ORIGINS if isinstance(settings.CORS_ORIGINS, list)
                   else settings.get_cors_origins(),
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
async def startup():
    await init_db()
    logger.info("RoCasScan Web Portal pornit (DB: %s)", settings.DATABASE_URL.split(':///')[0])


@app.get("/health")
async def health():
    return {"status": "ok", "app": "RoCasScan Web Portal"}


# ── Routere RoCas (R1..R8) ──────────────────────────────────────────────────
app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(uploads.router)
app.include_router(jobs.router)
app.include_router(artifacts.router)
app.include_router(devices.router)
app.include_router(copilot.router)
from routers import themes
app.include_router(themes.router)
app.include_router(llm_models.router)
app.include_router(capture.router)
app.include_router(admin.router)
app.include_router(public.router)
app.include_router(solidcraft.router)
from routers import settings_scaffold
app.include_router(settings_scaffold.router)

from pathlib import Path
# Static: servește frontend/dist dacă există (un singur origin pentru LAN/demo)
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi import HTTPException as _HTTPException
_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
# Motor SolidCraft (aplicație web externă) — montat ÎNAINTE de catch-all SPA
_engine_dist = Path(__file__).resolve().parent.parent.parent / "solidcraft-engine" / "dist"
if (_engine_dist / "engine.js").is_file():
    app.mount("/eng-swc", StaticFiles(directory=str(_engine_dist), html=True), name="solidcraft-engine-app")

if (_dist / "index.html").is_file():
    app.mount("/assets", StaticFiles(directory=str(_dist / "assets")), name="spa-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        """SPA fallback: orice GET non-API primește index.html (rutele /rocas/...)."""
        if full_path.startswith("api/") or full_path == "api":
            raise HTTPException(status_code=404, detail="Endpoint inexistent")
        # Motor SolidCraft: servește fișierele din dist-ul dedicat
        if full_path.startswith(("eng-swc/", "sc-engine/")):
            ef = _engine_dist / full_path[len("eng-swc/"):] if full_path.startswith("eng-swc/") else _engine_dist / full_path[len("sc-engine/"):].rstrip("/")
            if ef.is_file():
                ct = "application/javascript" if ef.suffix == ".js" else "text/html" if ef.suffix == ".html" else "application/octet-stream"
                return FileResponse(ef, media_type=ct)
            return FileResponse(_engine_dist / "index.html", media_type="text/html")
        f = _dist / full_path
        if full_path and f.is_file():
            return FileResponse(f)
        return FileResponse(_dist / "index.html")
