import logging
"""R7/D5+ADR-6: copilot LLM per proiect, guardrails: schema „rețetă” validată jsonschema."""
import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db
from config import settings
from models import User, Project, CopilotMessage
from security import get_current_user
from schemas.rocas import CopilotChatIn, CopilotChatOut, Recipe, RecipeStep

router = APIRouter(prefix="/api/rocas", tags=["rocas-copilot"])

RECIPE_JSONSCHEMA = {
    "type": "object",
    "required": ["name", "steps"],
    "properties": {
        "name": {"type": "string"},
        "steps": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["tool"],
                "properties": {
                    "tool": {"type": "string"},
                    "params": {"type": "object"},
                },
            },
        },
        "notes": {"type": "string"},
    },
}


async def _own_project(db: AsyncSession, project_id: str, user: User) -> Project:
    project = (await db.execute(select(Project).where(
        Project.id == project_id, Project.owner_id == user.id))).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Proiect inexistent")
    return project


def _demo_recipe(prompt: str) -> Recipe:
    """Rețete locale demo — scripturi JSON SolidCraft (decizie 4, nota v0.4),
    deterministic, etichetat source='demo'. Tools = actions SolidCraft validate."""
    p = prompt.lower()
    if any(k in p for k in ["decim", "redus", "usor", "ușor", "light"]):
        return Recipe(name="Script SolidCraft: mesh-optimizare + STEP",
                      steps=[RecipeStep(tool="import_mesh", params={"format": "stl"}),
                             RecipeStep(tool="mesh_body", params={"ref": "scan"}),
                             RecipeStep(tool="measure", params={"volume": True, "area": True}),
                             RecipeStep(tool="export_step", params={"target": "fusion360"})],
                      notes="Script demo: mesh body + măsurători vol/arie; STEP AP242 pentru Fusion 360.")
    if any(k in p for k in ["curat", "clean", "water", "impermeab", "solid"]):
        return Recipe(name="Script SolidCraft: curățare + închidere",
                      steps=[RecipeStep(tool="import_mesh", params={"format": "stl"}),
                             RecipeStep(tool="mesh_body", params={"ref": "scan"}),
                             RecipeStep(tool="mesh.convert", params={"only": "closed_section"}),
                             RecipeStep(tool="export_stl", params={"binary": True})],
                      notes="Script demo: componentele mici se elimină înainte de conversie (SolidCraft).")
    if any(k in p for k in ["uniform", "netez", "smooth", "estetic"]):
        return Recipe(name="Script SolidCraft: refacere parametrică",
                      steps=[RecipeStep(tool="add_sketch", params={"plane": "XZ"}),
                             RecipeStep(tool="add_extrude", params={"depth_mm": 20}),
                             RecipeStep(tool="add_fillet", params={"radius_mm": 3}),
                             RecipeStep(tool="export_step", params={"target": "blender"})],
                      notes="Script demo: sketch parametric + extrude + fillet; STEP pentru Blender.")
    return Recipe(name="Script SolidCraft (implicit)",
                  steps=[RecipeStep(tool="add_sketch", params={"plane": "XY"}),
                         RecipeStep(tool="add_extrude", params={"depth_mm": 10}),
                         RecipeStep(tool="measure", params={"volume": True}),
                         RecipeStep(tool="export_step", params={"target": "fusion360"})],
                  notes="Script demo implicit: extrude parametric + măsurători + STEP AP242.")


async def _llm_recipe(prompt: str, project=None):
    """LLM real per proiect:
    - llm_mode=local + llm_model → Ollama (OLLAMA_HOST, /api/chat; rulează modelul cerut).
    - llm_mode=cloud → endpoint OpenAI-compat (ROCA_LLM_BASE_URL), model din proiect sau default.
    Orice eșec → fallback onest la rețete demo (source='demo')."""
    try:
        import httpx
        if project is not None and project.llm_mode == "local" and project.llm_model:
            if not settings.LLM_BASE_URL and ":" in project.llm_model:
                # model dinregistrul Ollama local (inclusiv :cloud cu remote_host)
                ollama_host = __import__("os").environ.get("OLLAMA_HOST", "http://172.20.0.1:11434")
                body = {
                    "model": project.llm_model,
                    "messages": [
                        {"role": "system", "content":
                            "Ești copilotul RoCasScan. Răspunzi DOAR cu JSON conform schemei: "
                            '{\"name\": str, \"steps\": [{\"tool\": str, \"params\": {}}], \"notes\": str}. '
                            "Tools permise (SolidCraft): add_sketch, add_extrude, add_revolve, add_sweep, add_loft, "
                            "add_fillet, add_chamfer, import_mesh, mesh_body, mesh.convert, measure, "
                            "export_step, export_stl, export_obj, export_3mf."},
                        {"role": "user", "content": prompt},
                    ],
                    "stream": False,
                    "options": {"num_predict": 220, "temperature": 0.2},
                }
                async with httpx.AsyncClient(timeout=45) as client:
                    r = await client.post(f"{ollama_host}/api/chat", json=body)
                    r.raise_for_status()
                    content = r.json()["message"]["content"]
                    start, end = content.find("{"), content.rfind("}")
                    if start == -1 or end <= start:
                        return None
                    data = __import__("json").loads(content[start:end + 1])
                    import jsonschema
                    jsonschema.validate(data, RECIPE_JSONSCHEMA)
                    return data
                # (nu se ajunge aici)
        if settings.LLM_BASE_URL:
            model = (project.llm_model if project is not None and project.llm_model
                     and ":" not in (project.llm_model or "x") else None) or settings.LLM_MODEL
            body = {
                "model": model,
                "messages": [
                    {"role": "system", "content":
                        "Ești copilotul RoCasScan. Răspunzi DOAR cu JSON conform schemei: "
                        '{"name": str, "steps": [{"tool": str, "params": {}}], "notes": str}. '
                        "Tools permise (SolidCraft): add_sketch, add_extrude, add_revolve, add_sweep, add_loft, "
                        "add_fillet, add_chamfer, import_mesh, mesh_body, mesh.convert, measure, "
                        "export_step, export_stl, export_obj, export_3mf."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.2,
            }
            headers = {"Authorization": f"Bearer {settings.LLM_API_KEY}"} if settings.LLM_API_KEY else {}
            async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT_SECONDS) as client:
                r = await client.post(f"{settings.LLM_BASE_URL.rstrip('/')}/chat/completions",
                                      json=body, headers=headers)
                r.raise_for_status()
                content = r.json()["choices"][0]["message"]["content"]
                start, end = content.find("{"), content.rfind("}")
                if start == -1 or end <= start:
                    return None
                data = __import__("json").loads(content[start:end + 1])
                import jsonschema
                jsonschema.validate(data, RECIPE_JSONSCHEMA)
                return data
    except Exception as e:
        logging.getLogger("rocas-copilot").warning("LLM %s → fallback demo", e)
        return None  # fallback onest la rețete demo


@router.post("/projects/{project_id}/copilot/chat", response_model=CopilotChatOut)
async def copilot_chat(project_id: str, body: CopilotChatIn,
                       user: User = Depends(get_current_user),
                       db: AsyncSession = Depends(get_db)):
    project = await _own_project(db, project_id, user)
    if project.llm_mode == "off":  # D5: toggle LLM per proiect
        raise HTTPException(status_code=403,
                            detail="Copilot dezactivat la nivel de proiect (llm_mode=off)")
    db.add(CopilotMessage(project_id=project.id, user_id=user.id, role="user",
                          content=body.prompt, meta={}))
    llm = await _llm_recipe(body.prompt, project=project)
    if llm is not None:
        recipe = Recipe.model_validate(llm)
        content = f"Script „{recipe.name}” cu {len(recipe.steps)} acțiuni (sursă: model configurat)."
        source = "llm"
    else:
        recipe = _demo_recipe(body.prompt)
        content = f"Script „{recipe.name}” cu {len(recipe.steps)} acțiuni (demo local — LLM neconfigurat)."
        source = "demo"
    msg = CopilotMessage(project_id=project.id, user_id=user.id, role="assistant",
                         content=content,
                         meta={"source": source, "recipe": recipe.model_dump()})
    db.add(msg)
    await db.commit()
    await db.refresh(msg)
    return CopilotChatOut(message_id=msg.id, content=content,
                          recipe=recipe, source=source, llm_mode=project.llm_mode)


@router.get("/projects/{project_id}/copilot/history")
async def copilot_history(project_id: str, user: User = Depends(get_current_user),
                          db: AsyncSession = Depends(get_db)):
    await _own_project(db, project_id, user)
    rows = (await db.execute(select(CopilotMessage).where(
        CopilotMessage.project_id == project_id)
        .order_by(CopilotMessage.created_date).limit(200))).scalars().all()
    return [{"id": m.id, "role": m.role, "content": m.content, "meta": m.meta,
             "created_date": m.created_date.isoformat()} for m in rows]
