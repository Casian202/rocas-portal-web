"""Endpointuri minimaliste pentru scaffold: /api/themes/* — evită 404-uri de bootstrap.
Portalul RoCas folosește brand fix (albastru + cyan); răspunsuri demo statice."""
from fastapi import APIRouter

router = APIRouter(prefix="/api/themes", tags=["rocas-scaffold"])


@router.get("/public")
async def themes_public():
    return []


@router.get("/{slug}/colors")
async def theme_colors(slug: str = "light"):
    """Colors RoCasScan brand (albastru adânc + cyan) — pentru theme context scaffold."""
    return {
        "primary": "#0A1A3C",
        "accent": "#22D3EE",
        "background": "#F6F8FC",
        "ink": "#0F1B33",
        "surface": "#FFFFFF",
        "muted": "#5B6B86",
        "border": "#E3E9F4",
    }
