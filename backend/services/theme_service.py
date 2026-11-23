"""
Theme Service — CRUD pentru teme (light, dark, custom).
Adminul poate crea, edita, clona și arhiva teme.
Userii pot selecta doar temele active (is_active=true).
"""
from typing import Dict, List, Optional, Union
from uuid import UUID as _UUID
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from models import Theme
import uuid
import logging

logger = logging.getLogger(__name__)


class ThemeService:
    """Service pentru gestionarea temelor de portal."""

    def __init__(self, db: AsyncSession):
        self.db = db

    @staticmethod
    def _to_uuid(theme_id):
        """Convert theme_id (string from URL or UUID object) to UUID.

        Necessary because PostgreSQL stores id as UUID, not VARCHAR.
        Without this conversion, queries fail with:
        `operator does not exist: uuid = character varying`.
        """
        if isinstance(theme_id, _UUID):
            return theme_id
        try:
            return _UUID(str(theme_id))
        except (ValueError, TypeError) as e:
            raise ValueError(f"Invalid theme_id format: {theme_id!r}") from e

    # ──────────────────────────────────────────────────────────────
    # READ
    # ──────────────────────────────────────────────────────────────

    async def get_all_themes(self, include_archived: bool = False) -> List[Dict]:
        """Returnează toate temele. Dacă include_archived=False, doar cele active."""
        stmt = select(Theme).order_by(Theme.is_builtin.desc(), Theme.name.asc())
        if not include_archived:
            stmt = stmt.where(Theme.is_active == True)
        result = await self.db.execute(stmt)
        themes = result.scalars().all()
        return [self._theme_to_dict(t) for t in themes]

    async def get_public_themes(self) -> List[Dict]:
        """Temele vizibile userilor — slug + name + is_dark + colors (compact)."""
        stmt = (
            select(Theme.id, Theme.slug, Theme.name, Theme.is_dark, Theme.is_builtin)
            .where(Theme.is_active == True)
            .order_by(Theme.is_builtin.desc(), Theme.name.asc())
        )
        result = await self.db.execute(stmt)
        rows = result.all()
        return [
            {
                "id": str(r.id),
                "slug": r.slug,
                "name": r.name,
                "is_dark": r.is_dark,
                "is_builtin": r.is_builtin,
            }
            for r in rows
        ]

    async def get_theme_by_id(self, theme_id) -> Optional[Dict]:
        """Returnează o temă după ID."""
        uuid_id = self._to_uuid(theme_id)
        result = await self.db.execute(select(Theme).where(Theme.id == uuid_id))
        theme = result.scalar_one_or_none()
        if not theme:
            return None
        return self._theme_to_dict(theme)

    async def get_theme_by_slug(self, slug: str) -> Optional[Dict]:
        """Returnează o temă după slug."""
        result = await self.db.execute(select(Theme).where(Theme.slug == slug))
        theme = result.scalar_one_or_none()
        if not theme:
            return None
        return self._theme_to_dict(theme)

    async def get_theme_colors(self, theme_id) -> Optional[Dict]:
        """Returnează doar culorile unei teme (pentru aplicare runtime)."""
        uuid_id = self._to_uuid(theme_id)
        result = await self.db.execute(
            select(Theme.colors).where(Theme.id == uuid_id)
        )
        row = result.one_or_none()
        return row[0] if row else None

    # ──────────────────────────────────────────────────────────────
    # CREATE
    # ──────────────────────────────────────────────────────────────

    async def create_theme(
        self,
        slug: str,
        name: str,
        colors: Dict,
        description: str = "",
        is_dark: bool = False,
        is_builtin: bool = False,
        created_by: str = "",
        parent_theme_id: Optional[str] = None,
    ) -> Dict:
        """Creează o temă nouă."""
        # Verifică unicitatea slug-ului
        existing = await self.get_theme_by_slug(slug)
        if existing:
            raise ValueError(f"O temă cu slug-ul '{slug}' există deja")

        theme = Theme(
            id=str(uuid.uuid4()),
            slug=slug,
            name=name,
            description=description,
            is_builtin=is_builtin,
            is_active=True,
            is_dark=is_dark,
            colors=colors,
            created_by=created_by,
            parent_theme_id=parent_theme_id,
        )
        self.db.add(theme)
        await self.db.commit()
        await self.db.refresh(theme)
        logger.info(f"Theme created: {slug} by {created_by}")
        return self._theme_to_dict(theme)

    async def clone_theme(
        self, source_id: str, new_name: str, new_slug: str, created_by: str = ""
    ) -> Dict:
        """Clonează o temă existentă (inclusiv culorile)."""
        source = await self.get_theme_by_id(source_id)
        if not source:
            raise ValueError("Tema sursă nu a fost găsită")

        return await self.create_theme(
            slug=new_slug,
            name=new_name,
            colors=source["colors"],
            description=f"Clonat din '{source['name']}'",
            is_dark=source["is_dark"],
            is_builtin=False,  # clona nu e niciodată builtin
            created_by=created_by,
            parent_theme_id=source_id,
        )

    # ──────────────────────────────────────────────────────────────
    # UPDATE
    # ──────────────────────────────────────────────────────────────

    async def update_theme(self, theme_id, updates: Dict) -> Dict:
        """Actualizează o temă. Doar câmpurile trimise sunt modificate."""
        uuid_id = self._to_uuid(theme_id)
        result = await self.db.execute(select(Theme).where(Theme.id == uuid_id))
        theme = result.scalar_one_or_none()
        if not theme:
            raise ValueError("Tema nu a fost găsită")

        if "name" in updates:
            theme.name = updates["name"]
        if "description" in updates:
            theme.description = updates["description"]
        if "colors" in updates:
            theme.colors = updates["colors"]
        if "is_dark" in updates:
            theme.is_dark = updates["is_dark"]
        if "is_active" in updates:
            theme.is_active = updates["is_active"]
        if "slug" in updates and updates["slug"] != theme.slug:
            # Verifică unicitate noul slug
            existing = await self.get_theme_by_slug(updates["slug"])
            if existing and existing["id"] != theme_id:
                raise ValueError(f"Slug-ul '{updates['slug']}' este deja folosit")
            theme.slug = updates["slug"]

        await self.db.commit()
        await self.db.refresh(theme)
        logger.info(f"Theme updated: {theme.slug}")
        return self._theme_to_dict(theme)

    # ──────────────────────────────────────────────────────────────
    # DELETE (soft — archive)
    # ──────────────────────────────────────────────────────────────

    async def archive_theme(self, theme_id) -> Dict:
        """Arhivează o temă (soft delete — is_active=false). Temelor builtin nu li se permite."""
        uuid_id = self._to_uuid(theme_id)
        result = await self.db.execute(select(Theme).where(Theme.id == uuid_id))
        theme = result.scalar_one_or_none()
        if not theme:
            raise ValueError("Tema nu a fost găsită")
        if theme.is_builtin:
            raise ValueError("Temele built-in nu pot fi arhivate")

        theme.is_active = False
        await self.db.commit()
        await self.db.refresh(theme)
        logger.info(f"Theme archived: {theme.slug}")
        return self._theme_to_dict(theme)

    async def restore_theme(self, theme_id) -> Dict:
        """Restaurează o temă arhivată."""
        uuid_id = self._to_uuid(theme_id)
        result = await self.db.execute(select(Theme).where(Theme.id == uuid_id))
        theme = result.scalar_one_or_none()
        if not theme:
            raise ValueError("Tema nu a fost găsită")
        theme.is_active = True
        await self.db.commit()
        await self.db.refresh(theme)
        return self._theme_to_dict(theme)

    async def hard_delete_theme(self, theme_id) -> bool:
        """Șterge definitiv o temă (DOAR pentru teme custom arhivate)."""
        result = await self.db.execute(select(Theme).where(Theme.id == theme_id))
        theme = result.scalar_one_or_none()
        if not theme:
            raise ValueError("Tema nu a fost găsită")
        if theme.is_builtin:
            raise ValueError("Temele built-in nu pot fi șterse")
        if theme.is_active:
            raise ValueError("Arhivează tema înainte de ștergere definitivă")

        await self.db.delete(theme)
        await self.db.commit()
        logger.info(f"Theme hard-deleted: {theme.slug}")
        return True

    # ──────────────────────────────────────────────────────────────
    # HELPERS
    # ──────────────────────────────────────────────────────────────

    def _theme_to_dict(self, theme: Theme) -> Dict:
        """Convertește un obiect Theme în dict pentru API."""
        return {
            "id": str(theme.id),
            "slug": theme.slug,
            "name": theme.name,
            "description": theme.description or "",
            "is_builtin": theme.is_builtin,
            "is_active": theme.is_active,
            "is_dark": theme.is_dark,
            "colors": theme.colors or {},
            "created_by": theme.created_by or "",
            "created_at": theme.created_at.isoformat() if theme.created_at else None,
            "updated_at": theme.updated_at.isoformat() if theme.updated_at else None,
            "parent_theme_id": str(theme.parent_theme_id) if theme.parent_theme_id else None,
        }