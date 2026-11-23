"""Endpointuri minimaliste pentru provider-ele de scaffold (SiteSettings). RoCas portal:
folosim valori demo statice — portalul nu administrează teme. Evită 404-uri de bootstrap."""
from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["rocas-scaffold"])


@router.get("/admin/settings")
async def admin_settings():
    return {
        "portal_name": "RoCasScan Web Portal",
        "site": {"siteName": "RoCasScan", "maintenance_mode": False},
        "branding": {"primary": "#0A1A3C", "accent": "#22D3EE"},
    }


@router.get("/themes/public")
async def themes_public():
    return []
