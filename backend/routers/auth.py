"""R1/D1: conturi & autentificare RoCas portal."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db
from config import settings
from models import User, Artifact, Project, UploadSession
from security import (hash_password, verify_password, create_access_token, get_current_user)
from schemas.rocas import RegisterIn, LoginIn, TokenOut, UserOut, MeOut, QuotaOut
from sqlalchemy.orm import aliased

router = APIRouter(prefix="/api/rocas/auth", tags=["rocas-auth"])


async def _quota(db: AsyncSession, user_id: str) -> QuotaOut:
    """R5/D1: folosit = artefacte stocate + bytes în sesii active."""
    proj = aliased(Project)
    art = aliased(Artifact)
    ses = aliased(UploadSession)
    res_art = await db.execute(
        select(func.coalesce(func.sum(art.size_bytes), 0)).join(
            proj, proj.id == art.project_id).where(proj.owner_id == user_id))
    res_ses = await db.execute(
        select(func.coalesce(func.sum(ses.received_bytes), 0)).join(
            proj, proj.id == ses.project_id).where(
            proj.owner_id == user_id, ses.status == "uploading"))
    used = int(res_art.scalar_one() or 0) + int(res_ses.scalar_one() or 0)
    return QuotaOut(used_bytes=used, limit_bytes=settings.QUOTA_BYTES)


@router.post("/register", response_model=TokenOut, status_code=201)
async def register(body: RegisterIn, db: AsyncSession = Depends(get_db)):
    exists = await db.execute(select(User).where(User.email == body.email.lower()))
    if exists.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="E-mail deja înregistrat")
    user = User(email=body.email.lower(), full_name=body.full_name,
                password_hash=hash_password(body.password))
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return TokenOut(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut)
async def login(body: LoginIn, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == body.email.lower()))
    user = result.scalar_one_or_none()
    if not user or not verify_password(body.password, user.password_hash):
        # mesaj generic — non-divulganță de existență a contului
        raise HTTPException(status_code=401, detail="E-mail sau parolă incorecte")
    return TokenOut(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


@router.get("/me", response_model=MeOut)
async def me(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return MeOut(user=UserOut.model_validate(user), quota=await _quota(db, user.id))
