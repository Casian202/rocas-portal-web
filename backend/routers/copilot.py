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
    """Rețete locale demo — deterministe, etichetate source='demo'."""
    p = prompt.lower()
    if any(k in p for k in ["decim", "redus", "usor", "ușor", "light"]):
        return Recipe(name="Optimizare mesh (decimare)",
                      steps=[RecipeStep(tool="decimate", params={"ratio": 0.25}),
                             RecipeStep(tool="smooth", params={"iterations": 5}),
                             RecipeStep(tool="export", params={"format": "stp"})],
                      notes="Rețetă demo: decimare 25% + netezire; export STEP pentru CAD.")
    if any(k in p for k in ["curat", "clean", "water", "impermeab", "solid"]):
        return Recipe(name="Curățare mesh (watertight)",
                      steps=[RecipeStep(tool="remove_isolated", params={"min_components": 12}),
                             RecipeStep(tool="fill_holes", params={"all": True}),
                             RecipeStep(tool="make_watertight", params={}),
                             RecipeStep(tool="export", params={"format": "stl"})],
                      notes="Rețetă demo: eliminare componente mici + închidere găuri.")
    if any(k in p for k in ["uniform", "netez", "smooth", "estetic"]):
        return Recipe(name="Netezire uniformă",
                      steps=[RecipeStep(tool="smooth", params={"iterations": 10}),
                             RecipeStep(tool="export", params={"format": "obj"})],
                      notes="Rețetă demo: 10 iterații netezire Laplacian; OBJ cu UV.")
    return Recipe(name="Reconstituire parametrică (implicit)",
                  steps=[RecipeStep(tool="denoise", params={"strength": 0.5}),
                         RecipeStep(tool="rebuild", params={"method": "poisson", "depth": 8}),
                         RecipeStep(tool="export", params={"format": "stp"})],
                  notes="Rețetă demo implicită: Poisson 8 + export STEP.")


async def _llm_recipe(prompt: str):
    """Apel OpenAI-compat doar dacă e configurat (D5: local sau cloud); altfel None → demo."""
    if not settings.LLM_BASE_URL:
        return None
    try:
        import httpx
        body = {
            "model": settings.LLM_MODEL,
            "messages": [
                {"role": "system", "content":
                    "Ești copilotul RoCasScan. Răspunzi DOAR cu JSON conform schemei: "
                    "{\"name\": str, \"steps\": [{\"tool\": str, \"params\": {}}], \"notes\": str}. "
                    "Tools permise: decimate, smooth, remove_isolated, fill_holes, make_watertight, "
                    "denoise, rebuild, export. Fără tool-uri în afara listei."},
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
            data = json.loads(content[start:end + 1])
            import jsonschema
            jsonschema.validate(data, RECIPE_JSONSCHEMA)
            return data
    except Exception:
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
    llm = await _llm_recipe(body.prompt)
    if llm is not None:
        recipe = Recipe.model_validate(llm)
        content = f"Rețetă „{recipe.name}” cu {len(recipe.steps)} pași (sursă: model configurat)."
        source = "llm"
    else:
        recipe = _demo_recipe(body.prompt)
        content = f"Rețetă „{recipe.name}” cu {len(recipe.steps)} pași (demo local — fără LLM configurat)."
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
