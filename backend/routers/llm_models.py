"""Catalog de modele LLM pentru proiecte: Ollama local (:11434 /api/tags, doar CITIRE —
nu încarcă modele) + modele cloud (configurate via ROCA_LLM_CLOUD_MODELS sau endpoint
OpenAI-compat /models). Owner cerință: selectare model per proiect la creare/setări."""
import os
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db
from config import settings
from models import User
from security import get_current_user

router = APIRouter(prefix="/api/rocas/llm", tags=["rocas-llm"])

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://172.20.0.1:11434")


def _split_name(name: str) -> dict:
    # ":cloud" sau prezența remote_host => model cloud (rulat remote)
    return {"name": name,
            "kind": "cloud" if (name.endswith(":cloud") or "cloud" in name) else "local"}


@router.get("/models")
async def list_models(user: User = Depends(get_current_user),
                      db: AsyncSession = Depends(get_db)):
    local, cloud, source = [], [], "none"
    try:
        import httpx
        async with httpx.AsyncClient(timeout=2.5) as client:
            r = await client.get(f"{OLLAMA_HOST}/api/tags")
            r.raise_for_status()
            for m in r.json().get("models", []):
                info = _split_name(m.get("name", ""))
                item = {"name": m.get("name"), "size_bytes": m.get("size", 0),
                        "kind": info["kind"],
                        "remote_host": m.get("remote_host") or None}
                (cloud if info["kind"] == "cloud" else local).append(item)
            source = f"ollama:{OLLAMA_HOST}"
    except Exception:
        source = "ollama-indisponibil"
    env_cloud = [c.strip() for c in os.environ.get("ROCA_LLM_CLOUD_MODELS", "gpt-4o-mini").split(',')
                 if c.strip()]
    known = {m["name"] for m in local + cloud}
    for c in env_cloud:
        if c not in known:
            cloud.append({"name": c, "size_bytes": 0, "kind": "cloud", "remote_host": None})
    if settings.LLM_BASE_URL:
        cloud.append({"name": f"{settings.LLM_MODEL} (OpenAI-compat)", "size_bytes": 0,
                      "kind": "cloud", "remote_host": settings.LLM_BASE_URL})
    return {"local": local, "cloud": cloud, "source": source}
