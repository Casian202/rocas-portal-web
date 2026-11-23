"""R8/ADR-3: registry dispozitive cu heartbeat + lease (demo 2h)."""
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from database import get_db
from config import settings
from models import User, Device
from security import get_current_user
from schemas.rocas import DeviceIn, DeviceOut

router = APIRouter(prefix="/api/rocas/devices", tags=["rocas-devices"])


def _state(device: Device) -> str:
    limit = datetime.utcnow() - timedelta(hours=settings.DEVICE_LEASE_HOURS)
    return "online" if (device.last_seen and device.last_seen >= limit) else "offline"


@router.post("", response_model=DeviceOut, status_code=201)
async def register_device(body: DeviceIn, user: User = Depends(get_current_user),
                          db=Depends(get_db)):
    device = Device(owner_id=user.id, name=body.name, platform=body.platform,
                    status="online", last_seen=datetime.utcnow())
    db.add(device)
    await db.commit()
    await db.refresh(device)
    return device


@router.get("", response_model=list[DeviceOut])
async def list_devices(user: User = Depends(get_current_user), db=Depends(get_db)):
    rows = (await db.execute(select(Device).where(Device.owner_id == user.id)
                             .order_by(Device.registered_date.desc()))).scalars().all()
    out = []
    for d in rows:
        data = DeviceOut.model_validate(d).model_dump()
        data["status"] = _state(d)
        out.append(data)
    return out


@router.post("/{device_id}/heartbeat", response_model=DeviceOut)
async def heartbeat(device_id: str, user: User = Depends(get_current_user), db=Depends(get_db)):
    device = (await db.execute(select(Device).where(
        Device.id == device_id, Device.owner_id == user.id))).scalar_one_or_none()
    if not device:
        raise HTTPException(status_code=404, detail="Dispozitiv inexistent")
    device.last_seen = datetime.utcnow()
    device.status = "online"
    await db.commit()
    await db.refresh(device)
    return device


@router.delete("/{device_id}", status_code=204)
async def delete_device(device_id: str, user: User = Depends(get_current_user), db=Depends(get_db)):
    device = (await db.execute(select(Device).where(
        Device.id == device_id, Device.owner_id == user.id))).scalar_one_or_none()
    if not device:
        raise HTTPException(status_code=404, detail="Dispozitiv inexistent")
    await db.delete(device)
    await db.commit()
