"""R2/D5: CRUD proiecte RoCas + toggle llm_mode per proiect."""
from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db
from models import User, Project, UploadSession, Job
from security import get_current_user
from schemas.rocas import ProjectIn, ProjectPatch, ProjectOut

router = APIRouter(prefix="/api/rocas/projects", tags=["rocas-projects"])


async def _counts(db: AsyncSession, project_id: str):
    n_up = await db.execute(select(func.count()).select_from(UploadSession)
                            .where(UploadSession.project_id == project_id))
    n_job = await db.execute(select(func.count()).select_from(Job)
                             .where(Job.project_id == project_id))
    return int(n_up.scalar_one()), int(n_job.scalar_one())


async def _own_project(db: AsyncSession, project_id: str, user: User) -> Project:
    """Doar owner: 404 (nu 403) — model non-divulganță RoCasScan."""
    result = await db.execute(select(Project).where(Project.id == project_id,
                                                    Project.owner_id == user.id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Proiect inexistent")
    return project


@router.get("", response_model=list[ProjectOut])
async def list_projects(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Project).where(Project.owner_id == user.id)
                              .order_by(Project.created_date.desc()))
    projects = result.scalars().all()
    out = []
    for p in projects:
        data = ProjectOut.model_validate(p).model_dump()
        n_up, n_job = await _counts(db, p.id)
        data["uploads_count"], data["jobs_count"] = n_up, n_job
        out.append(data)
    return out


@router.post("", response_model=ProjectOut, status_code=201)
async def create_project(body: ProjectIn, user: User = Depends(get_current_user),
                         db: AsyncSession = Depends(get_db)):
    project = Project(owner_id=user.id, name=body.name,
                      description=body.description, llm_mode=body.llm_mode,
                      llm_model=body.llm_model)
    db.add(project)
    await db.commit()
    await db.refresh(project)
    return project


@router.get("/{project_id}", response_model=ProjectOut)
async def get_project(project_id: str, user: User = Depends(get_current_user),
                      db: AsyncSession = Depends(get_db)):
    project = await _own_project(db, project_id, user)
    data = ProjectOut.model_validate(project).model_dump()
    n_up, n_job = await _counts(db, project.id)
    data["uploads_count"], data["jobs_count"] = n_up, n_job
    return data


@router.patch("/{project_id}", response_model=ProjectOut)
async def patch_project(project_id: str, body: ProjectPatch,
                        user: User = Depends(get_current_user),
                        db: AsyncSession = Depends(get_db)):
    project = await _own_project(db, project_id, user)
    if body.name is not None:
        project.name = body.name
    if body.description is not None:
        project.description = body.description
    if body.llm_mode is not None:  # D5: toggle LLM per proiect
        project.llm_mode = body.llm_mode
    if body.llm_model is not None:
        project.llm_model = body.llm_model
    if body.is_public is not None:  # vitrină publică
        if body.is_public and not project.is_public:
            project.published_date = datetime.utcnow()
        project.is_public = body.is_public
        if not body.is_public:
            project.published_date = None
    db.add(project)
    await db.commit()
    await db.refresh(project)
    return project


@router.get("/{project_id}/scene")
async def get_scene(project_id: str, user: User = Depends(get_current_user),
                    db: AsyncSession = Depends(get_db)):
    """Scena SolidCraft salvată (JSON): script, timeline, artefact referențiat."""
    await _own_project(db, project_id, user)
    project = (await db.execute(select(Project).where(Project.id == project_id,
                                                      Project.owner_id == user.id))).scalar_one()
    return {"project_id": project.id, "scene": project.scene or {}}


@router.put("/{project_id}/scene", status_code=200)
async def put_scene(project_id: str, scene: dict, user: User = Depends(get_current_user),
                    db: AsyncSession = Depends(get_db)):
    await _own_project(db, project_id, user)
    project = (await db.execute(select(Project).where(Project.id == project_id,
                                                      Project.owner_id == user.id))).scalar_one()
    project.scene = scene
    db.add(project)
    await db.commit()
    return {"project_id": project.id, "saved": True, "updated_date": datetime.utcnow().isoformat()}


@router.delete("/{project_id}", status_code=204)
async def delete_project(project_id: str, user: User = Depends(get_current_user),
                         db: AsyncSession = Depends(get_db)):
    project = await _own_project(db, project_id, user)
    await db.delete(project)
    await db.commit()
