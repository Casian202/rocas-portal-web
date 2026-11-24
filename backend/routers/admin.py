"""Setări admin (meniu Administrare): SolidCraft, stive LLM etc. JSON per cheie."""
import os
from fastapi import APIRouter, Depends, HTTPException
from config import settings
from sqlalchemy import select
from database import get_db
from models import User, AdminSetting
from security import get_current_user

router = APIRouter(prefix="/api/rocas/admin", tags=["rocas-admin"])
ALLOWED_KEYS = {"solidcraft", "llm_defaults", "portal"}

DEFAULT_SOLIDCRAFT = {
    "engine_url": os.environ.get("ROCA_SOLIDCRAFT_URL", "http://solidcraft-engine:7400"),
    "model_default": "",          # gol = modelul ales per proiect
    "export_targets": ["step", "stl", "obj", "3mf"],
    "gpu_tiers": ["3060", "4090"],
    "allow_public_export": False,
}


def _require_admin(user: User):
    admin_email = (settings.ADMIN_EMAIL or os.environ.get("ROCA_ADMIN_EMAIL", "")).lower()
    if not (user.role == "admin" or (admin_email and user.email == admin_email)):
        raise HTTPException(status_code=403, detail="Doar administratorul portalului")


async def _get_setting(db, key: str) -> dict:
    row = (await db.execute(select(AdminSetting).where(AdminSetting.key == key))).scalar_one_or_none()
    if row is None:
        if key == "solidcraft":
            return DEFAULT_SOLIDCRAFT
        return {}
    return row.value


@router.get("/settings/{key}")
async def get_setting(key: str, user: User = Depends(get_current_user), db=Depends(get_db)):
    _require_admin(user)
    if key not in ALLOWED_KEYS:
        raise HTTPException(status_code=404, detail="Cheie necunoscută")
    return {"key": key, "value": await _get_setting(db, key)}


@router.put("/settings/{key}")
async def put_setting(key: str, value: dict, user: User = Depends(get_current_user), db=Depends(get_db)):
    _require_admin(user)
    if key not in ALLOWED_KEYS:
        raise HTTPException(status_code=404, detail="Cheie necunoscută")
    row = (await db.execute(select(AdminSetting).where(AdminSetting.key == key))).scalar_one_or_none()
    if row is None:
        row = AdminSetting(key=key, value=value)
        db.add(row)
    else:
        row.value = value
    await db.commit()
    return {"key": key, "value": row.value}
