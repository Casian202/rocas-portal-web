"""SolidCraft motor în portal (real, pe boxă): aplicare parametrică de ops pe scanări
cu trimesh + export fișiere (STEP facet B-REP real, STL, OBJ, GLB, PLY).
Settings sincronizate: engine/engine_url + export_targets din AdminSetting('solidcraft')."""
import json
import os
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from config import settings
from models import User, Project, Artifact, Job
from security import get_current_user
from schemas.rocas import JobOut
from services.step_writer import mesh_to_step

router = APIRouter(prefix="/api/rocas/projects", tags=["rocas-solidcraft"])

import trimesh  # după instalează în venv
import numpy as np

ALLOWED_OPS = {
    "import", "transform", "mirror", "decimate", "measure", "repair_info", "rename",
}
OP_SCHEMA = {
    "type": "object",
    "required": ["ops"],
    "properties": {
        "ops": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["tool"],
                "properties": {
                    "tool": {"enum": list(ALLOWED_OPS - {"import"})},
                    "params": {"type": "object"},
                },
            },
        }
    },
}


class OpsIn(BaseModel):
    artifact_id: str
    ops: list[dict] = Field(max_length=24)
    name: Optional[str] = Field(default=None, max_length=120)


class ExportIn(BaseModel):
    artifact_id: str
    format: str = Field(default="step", pattern="^(step|stl|obj|glb|ply)$")


def _load_jsonschema():
    """Validare ops cu jsonschema (guardrails — schema SolidCraft din portal)."""
    import jsonschema
    return lambda data: jsonschema.validate(data, OP_SCHEMA)


async def _load_artifact_mesh(db: AsyncSession, project, artifact_id: str) -> trimesh.Trimesh:
    row = (await db.execute(select(Artifact, Project)
        .join(Project, Project.id == Artifact.project_id)
        .where(Artifact.id == artifact_id,
               Project.owner_id == project.owner_id,
               Artifact.project_id == project.id))).first()
    if not row:
        raise HTTPException(status_code=404, detail="Artefact inexistent în proiect")
    artifact = row[0]
    path = Path(settings.STORAGE_DIR) / artifact.path
    if not path.is_file():
        raise HTTPException(status_code=410, detail="Fișier indisponibil")
    fmt = (artifact.format or Path(artifact.name).suffix.lstrip('.')).lower()
    try:
        mesh = trimesh.load(str(path), force='mesh', file_type=fmt if fmt in ("stl", "obj", "ply", "glb") else None)
    except Exception as e:
        raise HTTPException(status_code=415, detail=f"Fișierul nu e mesh încărcabil ({e})")
    if not isinstance(mesh, trimesh.Trimesh):
        raise HTTPException(status_code=415, detail="Tip de geometrie nesuportat (nu mesh)")
    return mesh


def _apply_ops(mesh: trimesh.Trimesh, ops: list[dict]) -> tuple[trimesh.Trimesh, list[dict]]:
    report = []
    for op in ops:
        tool = op.get("tool")
        params = op.get("params", {}) or {}
        if tool == "transform":
            import math
            translate = params.get("translate", [0, 0, 0])
            scale = float(params.get("scale", 1.0))
            rot_deg = float(params.get("rotate_z_deg", 0.0))
            M = trimesh.transformations.rotation_matrix(math.radians(rot_deg), [0, 0, 1])
            M[:3, :3] *= scale
            M[:3, 3] = [float(translate[0]), float(translate[1]), float(translate[2])]
            mesh = mesh.copy()
            mesh.apply_transform(M)
            report.append({"tool": "transform", "ok": True,
                           "note": f"scale={scale}, rotz={rot_deg}°, trans={translate}"})
        elif tool == "mirror":
            axis = params.get("axis", "y")
            M = trimesh.transformations.reflection_matrix([0, 0, 0],
                                                          {"x": [1, 0, 0], "y": [0, 1, 0], "z": [0, 0, 1]}[axis])
            mesh = mesh.copy()
            mesh.apply_transform(M)
            report.append({"tool": "mirror", "ok": True, "note": f"axa {axis}"})
        elif tool == "decimate":
            ratio = min(0.9, max(0.05, float(params.get("ratio", 0.5))))
            target = max(50, int(len(mesh.faces) * ratio))
            if target < len(mesh.faces):
                clusters = trimesh.geometry.vertices_to_groups(np.arange(len(mesh.vertices))) if False else None
                # decimare prin clustering-weld: cuantizăm vârfurile + re-weld
                q = 1.0 / (1.0 + (1.0 - ratio) * 24.0)
                snapped = np.round(np.asarray(mesh.vertices) / (mesh.extents.max() * q + 1e-9)) * mesh.extents.max() * q
                mesh2 = mesh.copy()
                mesh2.vertices = snapped
                mesh2.merge_vertices()
                mesh2.update_faces(mesh2.nondegenerate_faces())
                mesh2.update_faces(mesh2.unique_faces())
                mesh2.remove_unreferenced_vertices()
                if len(mesh2.faces) > 0:
                    mesh = mesh2
                report.append({"tool": "decimate", "ok": True,
                               "note": f"fețe {len(mesh.faces)} (ținta {target})"})
        elif tool == "measure":
            report.append({"tool": "measure", "ok": True,
                           "volume": round(float(abs(mesh.volume)), 2),
                           "area": round(float(mesh.area), 2),
                           "watertight": bool(mesh.is_watertight),
                           "extents": [round(float(x), 2) for x in mesh.extents]})
        elif tool == "repair_info":
            issues = []
            if mesh.is_watertight is False:
                issues.append("mesh deschis")
            if len(mesh.split(only_watertight=False)) > 1:
                issues.append(f"{len(mesh.split(only_watertight=False))} componente")
            report.append({"tool": "repair_info", "ok": True, "issues": issues or ["nimic evident"]})
        elif tool == "rename":
            report.append({"tool": "rename", "ok": True,
                           "note": str(params.get("note", ""))[:80]})
        else:
            report.append({"tool": tool, "ok": False, "note": "tool necunoscut"})
    return mesh, report


def _save_mesh_artifact(db: AsyncSession, project, mesh: trimesh.Trimesh, name: str,
                        source_artifact_id: str, user_id: str) -> Artifact:
    rel_dir = f"solidcraft/{uuid.uuid4().hex[:10]}"
    out_path = Path(settings.STORAGE_DIR) / rel_dir / f"{name}.stl"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    mesh.export(str(out_path), file_type='stl')
    artifact = Artifact(project_id=project.id, kind="mesh",
                        name=f"{name}.stl", format="stl",
                        size_bytes=out_path.stat().st_size,
                        sha256=None, path=rel_dir + f"/{name}.stl")
    db.add(artifact)
    db.add(project)
    return artifact


async def _own_project(db: AsyncSession, project_id: str, user: User) -> Project:
    project = (await db.execute(select(Project).where(
        Project.id == project_id, Project.owner_id == user.id))).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Proiect inexistent")
    return project


@router.post("/{project_id}/solidcraft/apply")
async def apply_ops(project_id: str, body: OpsIn, user: User = Depends(get_current_user),
                    db: AsyncSession = Depends(get_db)):
    project = await _own_project(db, project_id, user)
    _load_jsonschema()(body.model_dump())
    mesh = await _load_artifact_mesh(db, project, body.artifact_id)
    mesh, report = _apply_ops(mesh, body.ops)
    name = (body.name or "solidcraft_result").strip().replace(' ', '_')[:60] or "solidcraft_result"
    artifact = _save_mesh_artifact(db, project, mesh, name, body.artifact_id, user.id)
    await db.commit()
    await db.refresh(artifact)
    return {"artifact": {"id": artifact.id, "name": artifact.name, "format": artifact.format,
                          "size_bytes": artifact.size_bytes, "kind": artifact.kind,
                          "download_url": f"/api/rocas/artifacts/{artifact.id}/download"},
            "report": report,
            "sincronizat": True}


@router.post("/{project_id}/solidcraft/import")
async def engine_import(request: Request, project_id: str,
                        name: str = "solidcraft_model",
                        user: User = Depends(get_current_user),
                        db: AsyncSession = Depends(get_db)):
    """Import geometrie din motorul SolidCraft (corp STL ca octet-stream).
    Același backend, același JWT: artefact nou kind=mesh în proiect."""
    import hashlib as _hashlib
    project = await _own_project(db, project_id, user)
    body = await request.body()
    if len(body) < 84:
        raise HTTPException(status_code=400, detail="STL invalid (sub dimensiunea minimă)")
    if len(body) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Fișier peste 20 MB")
    # validare: numărul de tri unghiuri declarat = consistent cu dimensiunea
    import struct as _struct
    try:
        tri_count = _struct.unpack('<I', body[80:84])[0]
        if len(body) < 84 + tri_count * 50:
            raise ValueError('inconsistent')
    except Exception:
        raise HTTPException(status_code=400, detail="STL binar invalid")
    ext_dir = f"engine/{uuid.uuid4().hex[:10]}"
    out = Path(settings.STORAGE_DIR) / ext_dir / f"{name}.stl"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(body)
    digest = _hashlib.sha256(body).hexdigest()
    artifact = Artifact(project_id=project.id, kind="mesh",
                        name=f"{name}.stl".replace(' ', '_'),
                        format="stl", size_bytes=len(body), sha256=digest,
                        path=ext_dir + f"/{name}.stl")
    db.add(artifact)
    await db.commit()
    await db.refresh(artifact)
    return {"artifact": {"id": artifact.id, "name": artifact.name, "kind": artifact.kind,
                          "size_bytes": artifact.size_bytes, "format": artifact.format,
                          "download_url": f"/api/rocas/artifacts/{artifact.id}/download",
                          "download_bytes": (settings.STORAGE_DIR + artifact.path) if False else len(body)},
            "saved": True}


@router.post("/{project_id}/solidcraft/export")
async def export_model(project_id: str, body: ExportIn, user: User = Depends(get_current_user),
                       db: AsyncSession = Depends(get_db)):
    project = await _own_project(db, project_id, user)
    # targets permise din setările sincronizate (AdminSetting solidcraft)
    targets_cfg = (await db.execute(
        select(__import__('models').AdminSetting).where(
            __import__('models').AdminSetting.key == "solidcraft"))).scalar_one_or_none()
    allowed = (targets_cfg.value.get("export_targets") if targets_cfg and targets_cfg.value
               else ["step", "stl", "obj", "glb", "ply"])
    if body.format not in allowed:
        raise HTTPException(status_code=403,
                            detail=f"Export {body.format} ne-acordat — destinații: {allowed} (Setări SolidCraft)")
    mesh = await _load_artifact_mesh(db, project, body.artifact_id)
    if body.format == "step":
        text = mesh_to_step(mesh, title=project.name)
        if not text:
            raise HTTPException(status_code=415, detail="Mesh gol — export imposibil")
        out = Path(settings.STORAGE_DIR) / f"exports/{uuid.uuid4().hex[:8]}/{project.name[:30]}.step"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding='utf-8')
        rel = str(out.relative_to(settings.STORAGE_DIR))
        artifact = Artifact(project_id=project.id, kind="mesh", name=project.name[:30] + ".step",
                            format="step", size_bytes=out.stat().st_size, path=rel)
        db.add(artifact)
        await db.commit()
        await db.refresh(artifact)
        return FileResponse(out, media_type="application/step", filename=artifact.name)
    out = Path(settings.STORAGE_DIR) / f"exports/{uuid.uuid4().hex[:8]}/solidcraft.{body.format}"
    out.parent.mkdir(parents=True, exist_ok=True)
    mesh.export(str(out), file_type=body.format)
    mt = {"stl": "model/stl", "obj": "text/plain", "glb": "model/gltf-binary", "ply": "application/octet-stream"}[body.format]
    return FileResponse(out, media_type=mt, filename=f"solidcraft.{body.format}")
