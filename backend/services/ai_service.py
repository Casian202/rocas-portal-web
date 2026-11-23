"""
AI Assistant Service - Integrates with Ollama or OpenAI-compatible AI providers.
Handles chat sessions, document context, and automatic ticket creation.
Supports configurable auth (none / bearer) and connection types (ollama / openai_compatible).
"""

import httpx
import json
import logging
import os
import re
import unicodedata
import uuid
from datetime import datetime, date, timezone
from typing import Optional, List, Dict, Any
from sqlalchemy import select, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from models import (
    AISettings, AIApplicationConfig, AIChatSession, AIMessageQuota,
    Application, User, SLA
)  # {{AUTO_TICKET_MODELS}} — Ticket/TicketStatus/Priority/Type se adauga daca proiectul vrea auto-tichetare

# Directory for converted document JSONs
BACKEND_DIR = os.path.dirname(os.path.dirname(__file__))  # /app/
AI_DOCS_DIR = os.path.join(BACKEND_DIR, "ai_docs")
UPLOAD_DIR = os.path.join(BACKEND_DIR, "uploads")
os.makedirs(AI_DOCS_DIR, exist_ok=True)

logger = logging.getLogger(__name__)

# Matches Ollama's error when the requested num_predict/max_tokens exceeds what
# the (often cloud-proxied) model supports, e.g.:
#   "max_tokens (128000) exceeds model's maximum output tokens (65536) for model qwen3.5"
_MAX_OUTPUT_TOKENS_RE = re.compile(r"maximum output tokens \((\d+)\)")


class AIService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ========================
    # SETTINGS MANAGEMENT
    # ========================

    async def get_settings(self) -> dict:
        """Get global AI settings, create default if not exists"""
        result = await self.db.execute(select(AISettings).limit(1))
        settings = result.scalar_one_or_none()
        if not settings:
            settings = AISettings(
                id=str(uuid.uuid4()),
                feature_enabled=False,
                auto_ticket_enabled=False,
                ai_provider="ollama",
                ai_connection_type="ollama",
                ai_api_url="http://localhost:11434",
                ai_model="",
                ai_auth_type="none",
                ai_api_key="",
                ai_temperature=7,
                ai_max_tokens=2048,
                system_prompt=""
            )
            self.db.add(settings)
            await self.db.commit()
            await self.db.refresh(settings)

        return {
            "id": settings.id,
            "feature_enabled": settings.feature_enabled,
            "auto_ticket_enabled": settings.auto_ticket_enabled,
            "ai_provider": settings.ai_provider,
            "ai_connection_type": settings.ai_connection_type or "ollama",
            "ai_api_url": settings.ai_api_url,
            "ai_model": settings.ai_model,
            "ai_auth_type": settings.ai_auth_type or "none",
            "ai_api_key": settings.ai_api_key or "",
            "ai_temperature": settings.ai_temperature,
            "ai_max_tokens": settings.ai_max_tokens,
            "system_prompt": settings.system_prompt,
            "quota_limit_user": settings.quota_limit_user if settings.quota_limit_user else 30,
            "quota_limit_admin": settings.quota_limit_admin if settings.quota_limit_admin else 80,
            "quota_extension_amount": settings.quota_extension_amount if settings.quota_extension_amount else 10,
            "updated_at": settings.updated_at.isoformat() if settings.updated_at else None
        }

    async def update_settings(self, data: dict, updated_by_id: str = None) -> dict:
        """Update AI settings"""
        result = await self.db.execute(select(AISettings).limit(1))
        settings = result.scalar_one_or_none()
        if not settings:
            settings = AISettings(id=str(uuid.uuid4()))
            self.db.add(settings)

        for key in [
            "feature_enabled", "auto_ticket_enabled", "ai_provider",
            "ai_connection_type", "ai_api_url", "ai_model", "ai_auth_type",
            "ai_api_key", "ai_temperature", "ai_max_tokens", "system_prompt",
            "quota_limit_user", "quota_limit_admin", "quota_extension_amount"
        ]:
            if key in data:
                setattr(settings, key, data[key])

        if updated_by_id:
            settings.updated_by_id = updated_by_id
        settings.updated_at = datetime.utcnow()

        await self.db.commit()
        await self.db.refresh(settings)
        return await self.get_settings()

    # ========================
    # APPLICATION CONFIGS
    # ========================

    async def get_app_configs(self) -> list:
        """Get all AI application configurations with app details"""
        result = await self.db.execute(select(Application).where(Application.status == "active"))
        apps = result.scalars().all()

        configs = []
        for app in apps:
            cfg_result = await self.db.execute(
                select(AIApplicationConfig).where(AIApplicationConfig.application_id == app.id)
            )
            cfg = cfg_result.scalar_one_or_none()

            configs.append({
                "application_id": app.id,
                "application_name": app.name,
                "application_icon": app.icon,
                "application_documents": app.documents or [],
                "enabled": cfg.enabled if cfg else False,
                "modules": cfg.modules if cfg else [],
                "selected_documents": cfg.selected_documents if cfg else [],
                "custom_context": cfg.custom_context if cfg else "",
                "config_id": cfg.id if cfg else None
            })

        return configs

    async def update_app_config(self, application_id: str, data: dict) -> dict:
        """Update AI config for an application"""
        result = await self.db.execute(
            select(AIApplicationConfig).where(AIApplicationConfig.application_id == application_id)
        )
        cfg = result.scalar_one_or_none()

        if not cfg:
            cfg = AIApplicationConfig(
                id=str(uuid.uuid4()),
                application_id=application_id
            )
            self.db.add(cfg)

        for key in ["enabled", "modules", "selected_documents", "custom_context"]:
            if key in data:
                setattr(cfg, key, data[key])

        cfg.updated_date = datetime.utcnow()
        await self.db.commit()
        await self.db.refresh(cfg)

        return {
            "id": cfg.id,
            "application_id": cfg.application_id,
            "enabled": cfg.enabled,
            "modules": cfg.modules,
            "selected_documents": cfg.selected_documents,
            "custom_context": cfg.custom_context
        }

    # ========================
    # AI DOCUMENT UPLOAD (B — 2026-10-21): încarcă document direct în panou
    # ========================

    async def attach_ai_document(self, application_id: str, file_url: str,
                                 title: str) -> dict:
        """Atașează (și încarcă) un document DOAR pentru contextul AI.

        Diferența față de `app.documents` (Admin→Aplicații): documentele aici
        NU apar în aplicație — trăiesc doar în AIApplicationConfig
        .selected_documents ale aplicației (izolate în panoul AI, cum a cerut
        Casian 2026-10-21). Verifică că fișierul există în uploads (urlul
        /api/files/...) ca conversia JSON să meargă imediat după.
        """
        app = (await self.db.execute(
            select(Application).where(Application.id == application_id)
        )).scalar_one_or_none()
        if app is None:
            return {"success": False, "error": "Aplicatia nu exista"}

        if not file_url or not file_url.startswith("/api/files/"):
            return {"success": False,
                    "error": "URL invalid — trebuie să fie un fișier încărcat (/api/files/...)"}

        # fișierul trebuie să existe deja (upload din /api/upload)
        filename = file_url.rsplit("/", 1)[-1]
        pdf_path = os.path.join(UPLOAD_DIR, filename)
        if not os.path.exists(pdf_path):
            return {"success": False, "error": f"Fișierul nu a fost găsit: {filename}"}

        cfg_result = await self.db.execute(
            select(AIApplicationConfig).where(
                AIApplicationConfig.application_id == application_id)
        )
        cfg = cfg_result.scalar_one_or_none()
        if cfg is None:
            cfg = AIApplicationConfig(
                id=str(uuid.uuid4()), application_id=application_id)
            self.db.add(cfg)

        docs = list(cfg.selected_documents or [])
        if not any((d.get("url") if isinstance(d, dict) else str(d)) == file_url
                   for d in docs):
            docs.append({"title": title or filename, "url": file_url,
                         "type": "ai_upload"})
            cfg.selected_documents = docs
            # FIX dedup-safety: flag_modified pentru JSONB care a fost mutat in-place
            from sqlalchemy.orm.attributes import flag_modified
            flag_modified(cfg, "selected_documents")
            cfg.updated_date = datetime.utcnow()
            await self.db.commit()
            await self.db.refresh(cfg)

        return {
            "success": True,
            "documents": cfg.selected_documents or [],
            "total": len(cfg.selected_documents or []),
        }

    async def detach_ai_document(self, application_id: str, file_url: str) -> dict:
        """Scoate un document din contextul AI (nu șterge fișierul din uploads)."""
        cfg_result = await self.db.execute(
            select(AIApplicationConfig).where(
                AIApplicationConfig.application_id == application_id)
        )
        cfg = cfg_result.scalar_one_or_none()
        if cfg is None:
            return {"success": False, "error": "Config AI inexistent"}

        docs = [d for d in (cfg.selected_documents or [])
                if (d.get("url") if isinstance(d, dict) else str(d)) != file_url]
        if len(docs) == len(cfg.selected_documents or []):
            return {"success": False, "error": "Documentul nu era atasat"}

        cfg.selected_documents = docs
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(cfg, "selected_documents")
        cfg.updated_date = datetime.utcnow()
        await self.db.commit()
        return {
            "success": True,
            "documents": cfg.selected_documents or [],
            "total": len(cfg.selected_documents or []),
        }

    # ========================
    # DOCUMENT CONVERSION (PDF a†’ JSON)
    # ========================

    @staticmethod
    def _sanitize_title(title: str) -> str:
        """Convert a document title to a safe filename (e.g. 'Aplicatia de Registratura' -> 'aplicatia_de_registratura')"""
        # Remove accents/diacritics
        title = unicodedata.normalize('NFKD', title).encode('ascii', 'ignore').decode('ascii')
        title = title.lower()
        # Replace non-alphanumeric chars with underscore
        title = re.sub(r'[^a-z0-9]+', '_', title)
        title = title.strip('_')
        return title[:80] if title else 'document'

    @staticmethod
    def _get_json_filename(doc: dict) -> str:
        """Generate a JSON filename based on document title (falls back to UUID if no title)"""
        if isinstance(doc, dict):
            title = doc.get("title", "")
            if title:
                return AIService._sanitize_title(title) + ".json"
            url = doc.get("url", "")
        else:
            url = str(doc)
        # Fallback: use UUID from URL
        basename = url.split("/")[-1] if "/" in url else url
        name_without_ext = os.path.splitext(basename)[0]
        return f"{name_without_ext}.json"

    @staticmethod
    def _get_json_path(doc: dict) -> str:
        """Get full path for the converted JSON file"""
        filename = AIService._get_json_filename(doc)
        return os.path.join(AI_DOCS_DIR, filename)

    @staticmethod
    def _extract_pdf_text(pdf_path: str) -> str:
        """Extract text content from a PDF file"""
        try:
            from pypdf import PdfReader
            reader = PdfReader(pdf_path)
            text_parts = []
            for i, page in enumerate(reader.pages):
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(f"--- Pagina {i+1} ---\n{page_text.strip()}")
            return "\n\n".join(text_parts)
        except Exception as e:
            logger.error(f"Error extracting PDF text from {pdf_path}: {e}")
            return ""

    @staticmethod
    def _pdf_url_to_filepath(url: str) -> str:
        """Convert a document URL (/api/files/uuid.pdf) to local file path"""
        filename = url.split("/")[-1] if "/" in url else url
        return os.path.join(UPLOAD_DIR, filename)

    async def convert_documents(self, application_id: str) -> dict:
        """Convert selected PDF documents to JSON for AI context"""
        # Get app config
        cfg_result = await self.db.execute(
            select(AIApplicationConfig).where(AIApplicationConfig.application_id == application_id)
        )
        cfg = cfg_result.scalar_one_or_none()
        if not cfg or not cfg.selected_documents:
            return {"success": False, "error": "Nu sunt documente selectate", "results": []}

        # Get app name for context
        app_result = await self.db.execute(
            select(Application).where(Application.id == application_id)
        )
        app = app_result.scalar_one_or_none()
        app_name = app.name if app else "Necunoscut"

        results = []
        total = len(cfg.selected_documents)

        for i, doc in enumerate(cfg.selected_documents):
            doc_title = doc.get("title", "Necunoscut") if isinstance(doc, dict) else str(doc)
            doc_url = doc.get("url", "") if isinstance(doc, dict) else str(doc)
            doc_type = doc.get("type", "unknown") if isinstance(doc, dict) else "unknown"

            try:
                pdf_path = self._pdf_url_to_filepath(doc_url)
                if not os.path.exists(pdf_path):
                    results.append({
                        "title": doc_title,
                        "status": "error",
                        "error": f"Fisierul nu a fost gasit: {pdf_path}"
                    })
                    continue

                # Extract text from PDF
                text_content = self._extract_pdf_text(pdf_path)
                if not text_content:
                    results.append({
                        "title": doc_title,
                        "status": "error",
                        "error": "Nu s-a putut extrage text din PDF"
                    })
                    continue

                # Build JSON structure
                json_data = {
                    "title": doc_title,
                    "application": app_name,
                    "application_id": application_id,
                    "source_url": doc_url,
                    "source_type": doc_type,
                    "converted_at": datetime.utcnow().isoformat(),
                    "pages_count": text_content.count("--- Pagina "),
                    "content": text_content
                }

                # Save JSON file
                json_path = self._get_json_path(doc)
                with open(json_path, "w", encoding="utf-8") as f:
                    json.dump(json_data, f, ensure_ascii=False, indent=2)

                file_size = os.path.getsize(json_path)
                results.append({
                    "title": doc_title,
                    "status": "success",
                    "json_file": os.path.basename(json_path),
                    "file_size": file_size,
                    "pages": json_data["pages_count"]
                })
                logger.info(f"Converted document '{doc_title}' -> {json_path} ({file_size} bytes)")

            except Exception as e:
                results.append({
                    "title": doc_title,
                    "status": "error",
                    "error": "Conversion failed"
                })
                logger.error(f"Error converting document '{doc_title}': {e}")

        success_count = sum(1 for r in results if r["status"] == "success")
        return {
            "success": success_count > 0,
            "total": total,
            "converted": success_count,
            "failed": total - success_count,
            "results": results
        }

    async def convert_module_documents(self, application_id: str, module_name: str) -> dict:
        """Convert PDF documents assigned to a specific module to JSON for AI context"""
        cfg_result = await self.db.execute(
            select(AIApplicationConfig).where(AIApplicationConfig.application_id == application_id)
        )
        cfg = cfg_result.scalar_one_or_none()
        if not cfg or not cfg.modules:
            return {"success": False, "error": "Nu sunt module configurate", "results": []}

        # Find module by name
        module_docs = []
        for mod in cfg.modules:
            if isinstance(mod, dict) and mod.get("name") == module_name:
                module_docs = mod.get("documents", [])
                break
            elif isinstance(mod, str) and mod == module_name:
                break

        if not module_docs:
            return {"success": False, "error": f"Modulul '{module_name}' nu are documente asignate", "results": []}

        app_result = await self.db.execute(select(Application).where(Application.id == application_id))
        app = app_result.scalar_one_or_none()
        app_name = app.name if app else "Necunoscut"

        results = []
        total = len(module_docs)

        for doc in module_docs:
            doc_title = doc.get("title", "Necunoscut") if isinstance(doc, dict) else str(doc)
            doc_url = doc.get("url", "") if isinstance(doc, dict) else str(doc)
            doc_type = doc.get("type", "unknown") if isinstance(doc, dict) else "unknown"

            try:
                pdf_path = self._pdf_url_to_filepath(doc_url)
                if not os.path.exists(pdf_path):
                    results.append({"title": doc_title, "status": "error", "error": "Fisierul nu a fost gasit"})
                    continue

                text_content = self._extract_pdf_text(pdf_path)
                if not text_content:
                    results.append({"title": doc_title, "status": "error", "error": "Nu s-a putut extrage text"})
                    continue

                json_data = {
                    "title": doc_title,
                    "application": app_name,
                    "application_id": application_id,
                    "module": module_name,
                    "source_url": doc_url,
                    "source_type": doc_type,
                    "converted_at": datetime.utcnow().isoformat(),
                    "pages_count": text_content.count("--- Pagina "),
                    "content": text_content
                }

                json_path = self._get_json_path(doc)
                with open(json_path, "w", encoding="utf-8") as f:
                    json.dump(json_data, f, ensure_ascii=False, indent=2)

                file_size = os.path.getsize(json_path)
                results.append({
                    "title": doc_title,
                    "status": "success",
                    "json_file": os.path.basename(json_path),
                    "file_size": file_size,
                    "pages": json_data["pages_count"]
                })
                logger.info(f"Module '{module_name}': converted '{doc_title}' -> {json_path}")
            except Exception as e:
                results.append({"title": doc_title, "status": "error", "error": "Conversion failed"})
                logger.error(f"Module convert error '{doc_title}': {e}")

        success_count = sum(1 for r in results if r["status"] == "success")
        return {
            "success": success_count > 0,
            "total": total,
            "converted": success_count,
            "failed": total - success_count,
            "results": results
        }

    def _load_document_contents(self, selected_documents: list) -> str:
        """Load converted JSON document contents for AI context"""
        if not selected_documents:
            return ""

        doc_texts = []
        for doc in selected_documents:
            json_path = self._get_json_path(doc)
            if os.path.exists(json_path):
                try:
                    with open(json_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    title = data.get("title", "Document")
                    content = data.get("content", "")
                    if content:
                        doc_texts.append(f"📄 {title}:\n{content}")
                except Exception as e:
                    logger.warning(f"Could not load document JSON {json_path}: {e}")
            else:
                doc_title = doc.get("title", doc) if isinstance(doc, dict) else str(doc)
                logger.debug(f"No converted JSON found for document '{doc_title}' at {json_path}")

        return "\n\n".join(doc_texts)

    # ========================
    # HTTP HELPERS
    # ========================

    @staticmethod
    def _is_running_in_docker() -> bool:
        """Detect if we're running inside a Docker container"""
        return os.path.exists("/.dockerenv") or os.environ.get("DOCKER_CONTAINER") == "1"

    @staticmethod
    def _get_docker_host_urls(api_url: str) -> list:
        """
        When running in Docker, localhost/127.0.0.1 in the URL won't reach the host.
        Returns a list of URLs to try: [docker-friendly URL, original URL].
        """
        urls = [api_url]
        if re.search(r'(localhost|127\.0\.0\.1)', api_url):
            docker_url = re.sub(r'(localhost|127\.0\.0\.1)', 'host.docker.internal', api_url)
            # Try the docker-friendly URL first
            urls = [docker_url, api_url]
        return urls

    def _resolve_api_urls(self, api_url: str) -> list:
        """
        Get list of URLs to try for connecting to the AI API.
        If in Docker and URL uses localhost, tries host.docker.internal first.
        """
        if self._is_running_in_docker():
            return self._get_docker_host_urls(api_url)
        return [api_url]

    def _build_headers(self, settings: AISettings) -> dict:
        """Build HTTP headers based on auth type"""
        headers = {"Content-Type": "application/json"}
        auth_type = settings.ai_auth_type or "none"
        if auth_type == "bearer" and settings.ai_api_key:
            headers["Authorization"] = f"Bearer {settings.ai_api_key}"
        return headers

    # ========================
    # AI CHAT
    # ========================

    async def _get_ai_settings_obj(self) -> Optional[AISettings]:
        result = await self.db.execute(select(AISettings).limit(1))
        return result.scalar_one_or_none()

    async def _check_app_access(self, user_email: Optional[str],
                                application_id: Optional[str]) -> bool:
        """FIX 2026-10-21 (SEC): aplicatia e accesibilă user-ului?

        Reguli (identice cu list_applications):
        - fără application_id => nimic de validat (chat general) => True;
        - admin / super-admin / agent => True;
        - user normal: visibility 'all' => True; altfel doar cu acces explicit
          în ApplicationUserAccess; aplicația inexistentă => False.
        Eșecuri tehnice => fail-closed (False) pentru application_id dat.
        """
        if not application_id:
            return True
        if not user_email:
            return True
        try:
            u = (await self.db.execute(
                select(User).where(User.email == user_email)
            )).scalar_one_or_none()
            if u is None:
                return False
            if u.is_super_admin or u.role in ("admin", "agent"):
                return True
            app = (await self.db.execute(
                select(Application).where(Application.id == application_id)
            )).scalar_one_or_none()
            if app is None:
                return False
            vis = getattr(app, 'visibility', 'all') or 'all'
            if vis == 'all':
                return True
            from models import ApplicationUserAccess
            acc = (await self.db.execute(
                select(ApplicationUserAccess)
                .where(ApplicationUserAccess.application_id == application_id)
            )).scalars().all()
            user_id_str = str(u.id)
            for a in acc:
                if str(a.user_id) == user_id_str:
                    return True
            return False
        except Exception:
            return False

    async def _build_system_prompt(self, session_type: str, application_id: str = None, module_name: str = None, user_email: str = None) -> str:
        """Build the system prompt based on context"""
        settings = await self._get_ai_settings_obj()
        base_prompt = settings.system_prompt if settings and settings.system_prompt else ""

        apps_result = await self.db.execute(select(Application).where(Application.status == "active"))
        apps = apps_result.scalars().all()

        app_list_lines = []
        for a in apps:
            app_list_lines.append(f'- id: "{a.id}" | nume: "{a.name}" | descriere: "{a.description or "Fara descriere"}"')
        app_list = "\n".join(app_list_lines)

        system_parts = [
            "Esti un asistent AI prietenos pentru un portal IT. Vorbesti natural, scurt si la obiect, ca un coleg de la helpdesk.",
            "Raspunzi DOAR in limba romana.",
            "NU folosi liste lungi, bullet points excesive sau formatare complicata.",
            "Raspunde scurt si conversational, maxim 2-3 propozitii pe mesaj.",
            "NU enumera optiuni sau tipuri de tichete decat daca utilizatorul cere explicit.",
            "",
            "REGULA DESPRE TICHETE:",
            "1. Incearca INTOTDEAUNA sa rezolvi problema intai. Pune intrebari, da solutii practice, una cate una.",
            "2. NU propune tichet pana cand NU ai sugerat CEL PUTIN 3 solutii/pasi de depanare SI utilizatorul a confirmat ca le-a incercat si nu au functionat.",
            "3. Abia dupa ce ai epuizat solutiile (minim 3 incercari), intreaba: 'Se pare ca am epuizat solutiile rapide. Vrei sa deschid un tichet de suport pentru tine?'",
            "4. Daca utilizatorul spune DA (da / vreau / deschide / ajuta-ma), INAINTE de a genera tichetul verfica: stii deja de la care aplicatie este problema (din context)? Daca NU, intreaba explicit: 'Pentru care aplicatie este problema?'",
            "5. Odata ce stii aplicatia, genereaza IMEDIAT DOAR blocul JSON ticket fara alt text, folosind EXACT id-ul din lista de aplicatii de mai jos:",
            "```ticket",
            '{"title": "...", "description": "...", "ticket_type": "...", "priority": "...", "application_id": "<id din lista>", "application_name": "<nume aplicatie>"}',
            "```",
            "6. NICIODATA nu genera blocul ticket inainte de a fi oferit cel putin 3 solutii sau daca utilizatorul nu a cerut explicit un tichet.",
            "7. Daca utilizatorul spune NU vrea tichet, continua sa ajuti sau propune alte abordari.",
            "8. In campul 'description' al tichetului include: problema raportata + solutiile incercate + 'Creat prin Asistentul AI'.",
            "9. Foloseste EXACT id-ul din lista de mai jos pentru application_id. NU inventa id-uri.",
            "",
            f"Aplicatiile disponibile in portal (id-uri exacte):\n{app_list}",
        ]

        if base_prompt:
            system_parts.append(f"\nInstructiuni suplimentare:\n{base_prompt}")

        if application_id:
            app_result = await self.db.execute(
                select(Application).where(Application.id == application_id)
            )
            app = app_result.scalar_one_or_none()
            if app:
                system_parts.append(f"\nContextul actual: aplicatia '{app.name}'")
                if app.description:
                    system_parts.append(f"Descriere aplicatie: {app.description}")

                cfg_result = await self.db.execute(
                    select(AIApplicationConfig).where(AIApplicationConfig.application_id == application_id)
                )
                cfg = cfg_result.scalar_one_or_none()
                if cfg:
                    if cfg.modules:
                        modules_display = []
                        module_specific_docs = []
                        for mod in cfg.modules:
                            if isinstance(mod, dict):
                                mod_name = mod.get("name", "")
                                modules_display.append(mod_name)
                                if module_name and mod_name == module_name:
                                    module_specific_docs = mod.get("documents", [])
                            else:
                                modules_display.append(str(mod))
                        if modules_display:
                            system_parts.append(f"Module disponibile: {', '.join(modules_display)}")
                        if module_name:
                            system_parts.append(f"Modulul curent selectat de utilizator: '{module_name}'")
                        if module_specific_docs:
                            mod_doc_ctx = self._load_document_contents(module_specific_docs)
                            if mod_doc_ctx:
                                system_parts.append(
                                    f"\nDocumente specifice modulului '{module_name}' (foloseste pentru raspuns):\n"
                                    + mod_doc_ctx
                                )
                    if cfg.custom_context:
                        system_parts.append(f"Context suplimentar: {cfg.custom_context}")
                    if cfg.selected_documents:
                        # Load actual document content from converted JSONs
                        doc_context = self._load_document_contents(cfg.selected_documents)
                        if doc_context:
                            system_parts.append(
                                "\nContinutul documentelor de referinta (foloseste aceste informatii pentru a raspunde):\n"
                                + doc_context
                            )

        # FIX 2026-10-21 (SEC): „ALWAYS load ALL enabled app document contexts"
        # scurgea conținut din aplicații la care user-ul nu are acces. Acum
        # încărcăm context documente DOAR din aplicațiile accesibile:
        # - admin/super-admin/agent: toate (comportament vechi);
        # - user normal: visibility='all' + cele cu acces explicit.
        accessible_app_ids: Optional[set] = None  # None = privilegiat (toate)
        if user_email:
            try:
                vu = (await self.db.execute(
                    select(User).where(User.email == user_email)
                )).scalar_one_or_none()
                if vu is not None and not (vu.is_super_admin or vu.role in ("admin", "agent")):
                    accessible_app_ids = set()
                    from models import ApplicationUserAccess as _AUA
                    _acc = await self.db.execute(
                        select(_AUA.application_id)
                        .join(User, User.id == _AUA.user_id)
                        .where(User.email == user_email)
                    )
                    for row in _acc.fetchall():
                        accessible_app_ids.add(row[0])
            except Exception:
                accessible_app_ids = None

        all_cfgs = await self.db.execute(
            select(AIApplicationConfig).where(AIApplicationConfig.enabled == True)
        )
        all_configs = all_cfgs.scalars().all()
        for cfg in all_configs:
            # Skip if already loaded above for the current application_id (to avoid duplicates)
            if application_id and cfg.application_id == application_id:
                continue
            if accessible_app_ids is not None and cfg.application_id not in accessible_app_ids:
                continue  # nu are acces — conținutul NU intră în prompt
            if cfg.selected_documents:
                app_r = await self.db.execute(
                    select(Application).where(Application.id == cfg.application_id)
                )
                app_obj = app_r.scalar_one_or_none()
                doc_content = self._load_document_contents(cfg.selected_documents)
                if doc_content and app_obj:
                    system_parts.append(
                        f"\nDocumente de referinta pentru '{app_obj.name}':\n{doc_content}"
                    )

        if session_type == "ticket_help":
            system_parts.append(
                "\nUtilizatorul a ales meniul 'Deschide un tichet' dar asta NU inseamna ca trebuie sa creezi tichetul imediat. "
                "Mai intai incearca sa rezolvi problema: intreaba ce problema are, da solutii practice una cate una. "
                "Aplica REGULA DESPRE TICHETE de mai sus: minim 3 solutii incercate inainte sa propui tichetul. "
                "Daca utilizatorul insista ca vrea direct un tichet fara depanare, atunci creeaza-l."
            )
        elif session_type == "free_chat":
            system_parts.append(
                "\nConversatie libera despre portal. Ajuti utilizatorul cu orice problema. "
                "Aplica REGULA DESPRE TICHETE de mai sus."
            )
        # {{MODULE_DOCS_CONTEXT}} — context chat derivat din modulele de documente
        # (pattern complet: templates/_reference/ai_service.APPLICATION-REFERENCE.py?)

    def _extract_ticket_data(self, response: str) -> Optional[dict]:
        """Extract ticket creation data from AI response if present.
        
        Handles malformed JSON (missing closing fence, unescaped newlines in
        description, non-standard ticket_type values, etc.) with a regex fallback.
        """
        VALID_TYPES = {"service_request", "incident", "problem", "change_request"}
        VALID_PRIORITIES = {"low", "medium", "high", "critical"}

        if "```ticket" not in response:
            return None

        # --- Step 1: extract the raw JSON block ---
        start = response.index("```ticket") + len("```ticket")
        # Find closing fence; if missing, take everything to end
        try:
            end = response.index("```", start)
        except ValueError:
            end = len(response)
        ticket_json = response[start:end].strip()

        # --- Step 2: try standard json.loads ---
        data = None
        try:
            data = json.loads(ticket_json)
        except json.JSONDecodeError:
            # --- Step 3: regex fallback for individual fields ---
            import re
            def _re_field(name: str) -> Optional[str]:
                m = re.search(
                    rf'"{name}"\s*:\s*"((?:[^"\\]|\\.)*)"', ticket_json, re.DOTALL
                )
                return m.group(1).replace("\\n", "\n") if m else None

            data = {
                "title":            _re_field("title")            or "Problema raportata prin AI",
                "description":      _re_field("description")      or "",
                "ticket_type":      _re_field("ticket_type")      or "service_request",
                "priority":         _re_field("priority")         or "medium",
                "application_id":   _re_field("application_id")   or "",
                "application_name": _re_field("application_name") or "",
            }
            logger.warning(
                f"json.loads failed for ticket JSON a€” used regex fallback. "
                f"Extracted: {data}"
            )

        if not isinstance(data, dict):
            return None

        # --- Step 4: normalise ticket_type to a valid enum value ---
        raw_type = str(data.get("ticket_type") or "").strip().lower().replace(" ", "_").replace("-", "_")
        if raw_type not in VALID_TYPES:
            # Try simple keyword mapping
            if "incident" in raw_type:
                raw_type = "incident"
            elif "problem" in raw_type or "problema" in raw_type:
                raw_type = "problem"
            elif "change" in raw_type or "schimb" in raw_type:
                raw_type = "change_request"
            else:
                raw_type = "service_request"
        data["ticket_type"] = raw_type

        # --- Step 5: normalise priority ---
        raw_prio = str(data.get("priority") or "").strip().lower()
        if raw_prio not in VALID_PRIORITIES:
            raw_prio = "medium"
        data["priority"] = raw_prio

        # --- Step 6: keep application_id and application_name if present ---
        if "application_id" in data and data["application_id"]:
            data["application_id"] = str(data["application_id"]).strip()
        if "application_name" in data and data["application_name"]:
            data["application_name"] = str(data["application_name"]).strip()

        return data

    @staticmethod
    def _extract_max_output_tokens(error_text: str) -> Optional[int]:
        """Parse the model's actual max output tokens from an Ollama error message."""
        m = _MAX_OUTPUT_TOKENS_RE.search(error_text or "")
        return int(m.group(1)) if m else None

    async def _persist_clamped_max_tokens(self, settings: AISettings, allowed: int) -> None:
        """Persist a clamped ai_max_tokens value so future requests don't repeat the error."""
        try:
            settings.ai_max_tokens = allowed
            settings.updated_at = datetime.utcnow()
            await self.db.commit()
        except Exception:
            logger.warning("Failed to persist clamped ai_max_tokens", exc_info=True)

    async def _call_ai_api(self, settings: AISettings, messages: list, model_override: str = None) -> str:
        """Call the AI API based on connection type, with Docker host fallback.
        model_override (F4): replaces settings.ai_model for this call only."""
        connection_type = settings.ai_connection_type or settings.ai_provider or "ollama"
        model = (model_override or settings.ai_model or "").strip()

        # Validate model is set
        if not model.strip():
            # Try to auto-detect first available model
            try:
                models = await self.get_available_models()
                if models:
                    model = models[0]
                    # Save it for next time
                    settings.ai_model = model
                    settings.updated_at = datetime.utcnow()
                    await self.db.commit()
                    logger.info(f"Auto-selected AI model: {model}")
                else:
                    raise Exception(
                        "Nu este selectat niciun model AI. "
                        "Mergeti la Asistent AI a†’ Incarcati Modele si selectati un model implicit."
                    )
            except Exception as e:
                if "Nu este selectat" in str(e):
                    raise
                raise Exception(
                    "Nu este selectat niciun model AI si nu s-au putut detecta modelele disponibile. "
                    "Configurati un model in panoul Asistent AI."
                )

        temperature = (settings.ai_temperature or 7) / 10.0
        max_tokens = settings.ai_max_tokens or 2048
        headers = self._build_headers(settings)
        base_url = (settings.ai_api_url or "").rstrip("/")
        urls_to_try = self._resolve_api_urls(base_url)

        last_error = None
        for api_url in urls_to_try:
            try:
                if connection_type == "ollama":
                    return await self._call_ollama(api_url, model, messages, temperature, max_tokens, headers)
                elif connection_type == "openai_compatible":
                    return await self._call_openai_compatible(api_url, model, messages, temperature, max_tokens, headers)
                else:
                    return await self._call_ollama(api_url, model, messages, temperature, max_tokens, headers)
            except (httpx.ConnectError, httpx.TimeoutException) as e:
                last_error = e
                logger.warning(f"AI API connection failed for {api_url}: {e}")
                continue
            except httpx.HTTPStatusError as e:
                # 4xx/5xx from the AI server (e.g. wrong model, 404, 410 Gone).
                last_error = e
                # FIX 2026-10-21: gard ResponseNotRead (body net citit pe stream)
                try:
                    _resp_text = e.response.text if e.response is not None else ""
                except Exception:
                    _resp_text = ""
                allowed = self._extract_max_output_tokens(_resp_text)
                if allowed and allowed < max_tokens:
                    # The configured ai_max_tokens exceeds what this model supports
                    # (common with Ollama cloud models). Clamp and retry once.
                    logger.warning(
                        f"ai_max_tokens ({max_tokens}) exceeds model limit ({allowed}) for {api_url}; "
                        f"retrying with clamped value and persisting it."
                    )
                    max_tokens = allowed
                    await self._persist_clamped_max_tokens(settings, allowed)
                    try:
                        if connection_type == "openai_compatible":
                            return await self._call_openai_compatible(api_url, model, messages, temperature, max_tokens, headers)
                        return await self._call_ollama(api_url, model, messages, temperature, max_tokens, headers)
                    except httpx.HTTPStatusError as e2:
                        last_error = e2
                        continue
                logger.warning(
                    f"AI API returned HTTP {e.response.status_code} for {api_url}: {e}"
                )
                continue

        # All URL candidates failed. Produce a user-friendly message instead
        # of leaking raw httpx error text like "Client Error '410 Gone' for url".
        if isinstance(last_error, httpx.HTTPStatusError):
            status = last_error.response.status_code
            # FIX 2026-10-21: gard ResponseNotRead și aici
            try:
                detail = (last_error.response.text or "")[:200]
            except Exception:
                detail = ""
            raise Exception(
                f"Serverul AI a raspuns cu HTTP {status}. "
                f"Verificati URL-ul si modelul setate in Admin Dashboard → Asistent AI. "
                f"({detail})"
            )
        raise last_error or Exception("Nu s-a putut conecta la API-ul AI")

    async def _call_ollama(self, api_url: str, model: str, messages: list, temperature: float, max_tokens: int, headers: dict) -> str:
        """Call Ollama API (/api/chat)"""
        url = f"{api_url.rstrip('/')}/api/chat"
        payload = {
            "model": model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens
            }
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
            return data.get("message", {}).get("content", "Nu am putut genera un raspuns.")

    async def _call_openai_compatible(self, api_url: str, model: str, messages: list, temperature: float, max_tokens: int, headers: dict) -> str:
        """Call OpenAI-compatible API (/v1/chat/completions)"""
        url = api_url.rstrip('/')
        if not url.endswith("/chat/completions"):
            if not url.endswith("/v1"):
                url = f"{url}/v1"
            url = f"{url}/chat/completions"

        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"]

    # ========================
    # STREAMING METHODS (token-by-token for instant UI feedback)
    # ========================

    async def _stream_ollama(self, api_url: str, model: str, messages: list, temperature: float, max_tokens: int, headers: dict):
        """Stream tokens from Ollama /api/chat (NDJSON, one JSON object per line)."""
        url = f"{api_url.rstrip('/')}/api/chat"
        payload = {
            "model": model,
            "messages": messages,
            "stream": True,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens
            }
        }
        async with httpx.AsyncClient(timeout=httpx.Timeout(300.0, connect=10.0)) as client:
            async with client.stream("POST", url, json=payload, headers=headers) as response:
                # FIX 2026-10-21: la 4xx/5xx citim body-ul ÎNAINTE de
                # raise_for_status — altfel e.response.text aruncă
                # httpx.ResponseNotRead („Attempted to access streaming
                # response content, without having called `read()`") și UI-ul
                # afișa mesajul brut httpx în loc de fallback-ul prietenos.
                if response.status_code >= 400:
                    await response.aread()
                response.raise_for_status()
                async for line in response.aiter_lines():
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    # Ollama sends {"message": {"content": "..."}, "done": false} per token
                    token = chunk.get("message", {}).get("content", "")
                    if token:
                        yield token
                    if chunk.get("done"):
                        return

    async def _stream_openai_compatible(self, api_url: str, model: str, messages: list, temperature: float, max_tokens: int, headers: dict):
        """Stream tokens from an OpenAI-compatible /v1/chat/completions endpoint (SSE)."""
        url = api_url.rstrip('/')
        if not url.endswith("/chat/completions"):
            if not url.endswith("/v1"):
                url = f"{url}/v1"
            url = f"{url}/chat/completions"

        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True
        }
        async with httpx.AsyncClient(timeout=httpx.Timeout(300.0, connect=10.0)) as client:
            async with client.stream("POST", url, json=payload, headers=headers) as response:
                # FIX 2026-10-21: aread() la 4xx/5xx înainte de raise_for_status
                # (vezi comentariul din _stream_ollama — ResponseNotRead raw la UI).
                if response.status_code >= 400:
                    await response.aread()
                response.raise_for_status()
                async for line in response.aiter_lines():
                    line = line.strip()
                    if not line or not line.startswith("data:"):
                        continue
                    data_str = line[len("data:"):].strip()
                    if data_str == "[DONE]":
                        return
                    try:
                        chunk = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue
                    # OpenAI: {"choices": [{"delta": {"content": "..."}}]}
                    delta = chunk.get("choices", [{}])[0].get("delta", {})
                    token = delta.get("content", "")
                    if token:
                        yield token

    async def _stream_ai_api(self, settings: AISettings, messages: list):
        """Async generator that yields tokens from the configured AI provider.

        Falls back to a single yield (whole response) if streaming fails, so the
        caller can always iterate the same way.
        """
        connection_type = settings.ai_connection_type or settings.ai_provider or "ollama"
        model = settings.ai_model or ""

        if not model.strip():
            try:
                models = await self.get_available_models()
                if models:
                    model = models[0]
                    settings.ai_model = model
                    settings.updated_at = datetime.utcnow()
                    await self.db.commit()
            except Exception:
                pass

        temperature = (settings.ai_temperature or 7) / 10.0
        max_tokens = settings.ai_max_tokens or 2048
        headers = self._build_headers(settings)
        base_url = (settings.ai_api_url or "").rstrip("/")
        urls_to_try = self._resolve_api_urls(base_url)

        last_error = None
        for api_url in urls_to_try:
            try:
                if connection_type == "ollama":
                    async for tok in self._stream_ollama(api_url, model, messages, temperature, max_tokens, headers):
                        yield tok
                    return
                elif connection_type == "openai_compatible":
                    async for tok in self._stream_openai_compatible(api_url, model, messages, temperature, max_tokens, headers):
                        yield tok
                    return
                else:
                    async for tok in self._stream_ollama(api_url, model, messages, temperature, max_tokens, headers):
                        yield tok
                    return
            except (httpx.ConnectError, httpx.TimeoutException, httpx.TransportError, httpx.StreamError) as e:
                # FIX 2026-10-21: și erorile de transport DURÂNT stream-ului
                # (ReadError „connection reset", RemoteProtocolError) trebuie să
                # dea retry pe URL-ul următor / fallback prietenos — înainte
                # scăpau raw spre UI prin chat_stream.
                last_error = e
                logger.warning(f"AI stream connection failed for {api_url}: {e}")
                continue
            except httpx.HTTPStatusError as e:
                last_error = e
                # FIX 2026-10-21: gard ResponseNotRead — la stream-urile unde
                # body-ul nu e citit, .text aruncă; tratăm ca body gol.
                try:
                    _resp_text = e.response.text if e.response is not None else ""
                except Exception:
                    _resp_text = ""
                allowed = self._extract_max_output_tokens(_resp_text)
                if allowed and allowed < max_tokens:
                    logger.warning(
                        f"ai_max_tokens ({max_tokens}) exceeds model limit ({allowed}) for {api_url}; "
                        f"retrying stream with clamped value and persisting it."
                    )
                    max_tokens = allowed
                    await self._persist_clamped_max_tokens(settings, allowed)
                    try:
                        if connection_type == "openai_compatible":
                            async for tok in self._stream_openai_compatible(api_url, model, messages, temperature, max_tokens, headers):
                                yield tok
                        else:
                            async for tok in self._stream_ollama(api_url, model, messages, temperature, max_tokens, headers):
                                yield tok
                        return
                    except httpx.HTTPStatusError as e2:
                        last_error = e2
                        continue
                logger.warning(f"AI API returned HTTP {e.response.status_code} for {api_url}: {e}")
                continue

        # Fallback: yield the error as a single token so the UI still updates.
        # FIX 2026-10-21: mesaj PRIETENOS, nu raw httpx — str(e) pe WriteError/
        # ReadError include „connection reset...", iar pe ResponseNotRead include
        # „Attempted to access streaming...". Traducem în cuvinte pentru utilizator.
        if last_error is not None:
            friendly = str(last_error)
            if "closed" in friendly.lower() or "reset" in friendly.lower():
                friendly = "conexiunea cu serverul AI s-a inchis neasteptat"
            elif isinstance(last_error, httpx.ResponseNotRead) or "read()" in friendly:
                friendly = "raspuns incomplet de la serverul AI"
            elif isinstance(last_error, httpx.TimeoutException):
                friendly = "timeout la conectarea cu serverul AI"
            elif isinstance(last_error, httpx.ConnectError):
                friendly = "nu s-a putut conecta la serverul AI"
            else:
                friendly = friendly[:120]
            yield f"Scuze, am intampinat o eroare la conectarea cu AI. ({friendly})"
        else:
            yield "Scuze, am intampinat o eroare la conectarea cu AI. (eroare necunoscuta)"

    # ========================
    # AUTO TICKET CREATION
    # ========================

    async def create_ticket_for_user(self, user_email: str, ticket_data: dict, session_id: str = None) -> dict:
        """Create a ticket on behalf of the user via AI"""
        settings = await self._get_ai_settings_obj()
        if not settings or not settings.auto_ticket_enabled:
            return {"error": "Automatic ticket creation is disabled"}

        user_result = await self.db.execute(select(User).where(User.email == user_email))
        user = user_result.scalar_one_or_none()
        if not user:
            return {"error": "User not found"}

        type_map = {
            "service_request": TicketType.SERVICE_REQUEST,
            "incident": TicketType.INCIDENT,
            "problem": TicketType.PROBLEM,
            "change_request": TicketType.CHANGE_REQUEST
        }
        priority_map = {
            "low": TicketPriority.LOW,
            "medium": TicketPriority.MEDIUM,
            "high": TicketPriority.HIGH,
            "critical": TicketPriority.CRITICAL
        }

        ticket_type = type_map.get(ticket_data.get("ticket_type", "service_request"), TicketType.SERVICE_REQUEST)
        priority = priority_map.get(ticket_data.get("priority", "medium"), TicketPriority.MEDIUM)

        sla_result = await self.db.execute(select(SLA).where(SLA.priority == priority))
        sla = sla_result.scalar_one_or_none()

        application_id = ticket_data.get("application_id")
        application_name = ticket_data.get("application_name")

        # 1. Try session context if not in ticket data
        if not application_id and session_id:
            sess_result = await self.db.execute(
                select(AIChatSession).where(AIChatSession.id == session_id)
            )
            sess = sess_result.scalar_one_or_none()
            if sess and sess.application_id:
                application_id = sess.application_id
                app_result = await self.db.execute(
                    select(Application).where(Application.id == sess.application_id)
                )
                app = app_result.scalar_one_or_none()
                if app:
                    application_name = app.name

        # 2. Validate application_id exists in DB (AI might hallucinate an ID)
        if application_id:
            app_check_result = await self.db.execute(
                select(Application).where(Application.id == application_id)
            )
            app_check_obj = app_check_result.scalar_one_or_none()
            if not app_check_obj:
                # Invalid ID from AI a€” clear it and try to match by name below
                logger.warning(f"AI provided unknown application_id={application_id} a€” will try name fallback")
                application_id = None
            else:
                application_name = app_check_obj.name

        # 3. Fallback: look up by name if we have name but no valid ID
        if not application_id and application_name:
            app_name_result = await self.db.execute(
                select(Application).where(
                    Application.name.ilike(f"%{application_name.strip()}%"),
                    Application.status == "active"
                )
            )
            matched_app = app_name_result.scalar_one_or_none()
            if matched_app:
                application_id = matched_app.id
                application_name = matched_app.name
                logger.info(f"Resolved application by name '{application_name}' a†’ id={application_id}")

        # 4. Last resort: scan chat history for any known application name
        if not application_id and session_id:
            sess_scan_result = await self.db.execute(
                select(AIChatSession).where(AIChatSession.id == session_id)
            )
            sess_scan = sess_scan_result.scalar_one_or_none()
            if sess_scan and sess_scan.messages:
                # Collect all user+assistant text from conversation
                convo_text = " ".join(
                    m.get("content", "") for m in sess_scan.messages
                ).lower()
                # Load all active apps and check if their name appears in the conversation
                all_apps_result = await self.db.execute(
                    select(Application).where(Application.status == "active")
                )
                all_apps = all_apps_result.scalars().all()
                best_match = None
                for app_obj in all_apps:
                    if app_obj.name.lower() in convo_text:
                        best_match = app_obj
                        break
                if best_match:
                    application_id = best_match.id
                    application_name = best_match.name
                    logger.info(f"Resolved application from conversation scan: '{application_name}' a†’ id={application_id}")

        from datetime import timedelta
        sla_due = None
        if sla:
            sla_due = datetime.utcnow() + timedelta(minutes=sla.resolution_time)

        ticket = Ticket(
            id=str(uuid.uuid4()),
            title=ticket_data.get("title", "Tichet creat prin AI Assistant"),
            description=ticket_data.get("description", ""),
            ticket_type=ticket_type,
            priority=priority,
            status=TicketStatus.NEW,
            requester_id=user.id,
            requester_email=user.email,
            requester_name=user.full_name,
            requester_department=user.department,
            application_id=application_id,
            application_name=application_name,
            sla_id=sla.id if sla else None,
            sla_due_date=sla_due,
            tags=["ai-created"],
            created_date=datetime.utcnow(),
            updated_date=datetime.utcnow()
        )

        self.db.add(ticket)
        await self.db.flush()  # get ticket.id before commit

        # Generate an AI-written summary comment for the ticket
        if session_id:
            ctx_result = await self.db.execute(
                select(AIChatSession).where(AIChatSession.id == session_id)
            )
            ctx_sess = ctx_result.scalar_one_or_none()
            if ctx_sess:
                ctx_sess.ticket_id = ticket.id
                if ctx_sess.messages:
                    # Build a condensed chat transcript for the AI to summarize
                    transcript_lines = []
                    for msg in ctx_sess.messages:
                        role = msg.get("role", "")
                        content = msg.get("content", "").strip()
                        if not content:
                            continue
                        if role == "assistant" and "```ticket" in content:
                            content = content[:content.index("```ticket")].strip()
                        if not content:
                            continue
                        if role == "user":
                            transcript_lines.append(f"Utilizator: {content}")
                        elif role == "assistant":
                            transcript_lines.append(f"Asistent: {content}")
                    transcript = "\n".join(transcript_lines)

                    # Ask the AI to write a professional helpdesk comment.
                    # Capped at 12 s so ticket creation never hangs; if the AI
                    # is slow/unavailable we fall back to a simple template.
                    summary_prompt = [
                        {"role": "system", "content": (
                            "Esti un agent IT helpdesk. Scrie un comentariu intern profesionist pentru un tichet de suport, "
                            "bazat pe conversatia de mai jos. Structura comentariului TREBUIE sa fie:\n"
                            "**Problema raportata:** [descrie problema utilizatorului pe scurt]\n"
                            "**Pasi de depanare efectuati:** [listeaza CE A INCERCAT utilizatorul, pe scurt, bullet points]\n"
                            "**Analiza asistentului AI:** [ce crezi ca ar putea fi cauza si ce ar trebui sa verifice agentul]\n"
                            "Scrie DOAR comentariul, fara alte cuvinte. Fii concis si profesionist. Raspunde in romana."
                        )},
                        {"role": "user", "content": f"Conversatie:\n{transcript}"}
                    ]
                    try:
                        import asyncio
                        settings_obj = await self._get_ai_settings_obj()
                        ai_summary = await asyncio.wait_for(
                            self._call_ai_api(settings_obj, summary_prompt),
                            timeout=12.0
                        )
                    except asyncio.TimeoutError:
                        logger.warning("AI summary generation timed out (12s) a€” using fallback template")
                        # Build a simple formatted summary from the raw transcript
                        user_msgs = [
                            m.get("content", "").strip()
                            for m in ctx_sess.messages
                            if m.get("role") == "user" and m.get("content", "").strip()
                        ]
                        ai_msgs = [
                            m.get("content", "").strip()[:200]
                            for m in ctx_sess.messages
                            if m.get("role") == "assistant" and m.get("content", "").strip()
                            and "```ticket" not in m.get("content", "")
                        ]
                        problem = user_msgs[0] if user_msgs else "Nespecificata"
                        steps = "\n".join(f"- {m}" for m in ai_msgs[-3:]) if ai_msgs else "- Fara pasi inregistrati"
                        ai_summary = (
                            f"**Problema raportata:** {problem}\n\n"
                            f"**Pasi de depanare efectuati:**\n{steps}\n\n"
                            f"**Analiza asistentului AI:** Tichet creat automat din conversatia cu asistentul AI. "
                            f"Agentul este rugat sa continue depanarea."
                        )
                    except Exception as e:
                        logger.warning(f"AI summary generation failed: {e}")
                        ai_summary = transcript  # last-resort fallback

                    from models import Comment
                    context_comment = Comment(
                        id=str(uuid.uuid4()),
                        ticket_id=ticket.id,
                        author_id=None,
                        author_name="Asistent AI",
                        author_email="ai-assistant@system",
                        author_role="ai",
                        text=ai_summary,
                        is_internal=False,
                        attachments=[],
                        created_date=datetime.utcnow()
                    )
                    self.db.add(context_comment)

        await self.db.commit()

        return {
            "ticket_id": ticket.id,
            "title": ticket.title,
            "status": "created",
            "ticket_type": ticket_data.get("ticket_type", "service_request"),
            "priority": ticket_data.get("priority", "medium")
        }

    # ========================
    # SESSION MANAGEMENT
    # ========================

    async def close_session(self, session_id: str) -> dict:
        result = await self.db.execute(
            select(AIChatSession).where(AIChatSession.id == session_id)
        )
        session = result.scalar_one_or_none()
        if session:
            session.status = "closed"
            await self.db.commit()
            return {"status": "closed"}
        return {"error": "Session not found"}

    async def get_session(self, session_id: str) -> Optional[dict]:
        result = await self.db.execute(
            select(AIChatSession).where(AIChatSession.id == session_id)
        )
        session = result.scalar_one_or_none()
        if not session:
            return None
        return {
            "id": session.id,
            "user_email": session.user_email,
            "session_type": session.session_type,
            "application_id": session.application_id,
            "ticket_id": session.ticket_id,
            "messages": session.messages or [],
            "status": session.status,
            "created_date": session.created_date.isoformat() if session.created_date else None
        }

    # ========================
    # AVAILABLE MODELS
    # ========================

    async def get_available_models(self) -> list:
        """Get list of available models from the configured AI endpoint"""
        settings = await self._get_ai_settings_obj()
        if not settings:
            return []

        headers = self._build_headers(settings)
        connection_type = settings.ai_connection_type or settings.ai_provider or "ollama"
        base_url = (settings.ai_api_url or "").rstrip("/")
        urls_to_try = self._resolve_api_urls(base_url)

        last_error = None
        for api_url in urls_to_try:
            try:
                if connection_type == "ollama":
                    async with httpx.AsyncClient(timeout=15.0) as client:
                        response = await client.get(f"{api_url}/api/tags", headers=headers)
                        response.raise_for_status()
                        data = response.json()
                        return [m.get("name", "") for m in data.get("models", [])]
                elif connection_type == "openai_compatible":
                    url = api_url
                    if not url.endswith("/models"):
                        if not url.endswith("/v1"):
                            url = f"{url}/v1"
                        url = f"{url}/models"
                    async with httpx.AsyncClient(timeout=15.0) as client:
                        response = await client.get(url, headers=headers)
                        response.raise_for_status()
                        data = response.json()
                        models = data.get("data", [])
                        return [m.get("id", m.get("name", "")) for m in models]
            except Exception as e:
                last_error = e
                logger.warning(f"Could not fetch AI models from {api_url}: {e}")
                continue

        if last_error:
            logger.warning(f"All model fetch attempts failed. Last error: {last_error}")
        return []

    async def test_connection(self) -> dict:
        """Test AI API connection and return available models"""
        settings = await self._get_ai_settings_obj()
        if not settings:
            return {"success": False, "error": "Nu sunt setari AI configurate"}

        headers = self._build_headers(settings)
        connection_type = settings.ai_connection_type or settings.ai_provider or "ollama"
        base_url = (settings.ai_api_url or "").rstrip("/")
        urls_to_try = self._resolve_api_urls(base_url)
        is_docker = self._is_running_in_docker()

        errors = []
        for api_url in urls_to_try:
            try:
                if connection_type == "ollama":
                    async with httpx.AsyncClient(timeout=15.0) as client:
                        response = await client.get(f"{api_url}/api/tags", headers=headers)
                        response.raise_for_status()
                        data = response.json()
                        models = [m.get("name", "") for m in data.get("models", [])]
                        result = {
                            "success": True,
                            "models": models,
                            "provider": "ollama",
                            "connection_type": connection_type,
                            "connected_url": api_url
                        }
                        if api_url != base_url:
                            result["note"] = f"Conectat prin {api_url} (Docker host bridge)"
                        return result
                elif connection_type == "openai_compatible":
                    url = api_url
                    if not url.endswith("/models"):
                        if not url.endswith("/v1"):
                            url = f"{url}/v1"
                        url = f"{url}/models"
                    async with httpx.AsyncClient(timeout=15.0) as client:
                        response = await client.get(url, headers=headers)
                        response.raise_for_status()
                        data = response.json()
                        models = [m.get("id", m.get("name", "")) for m in data.get("data", [])]
                        result = {
                            "success": True,
                            "models": models,
                            "provider": "openai_compatible",
                            "connection_type": connection_type,
                            "connected_url": api_url
                        }
                        if api_url != base_url:
                            result["note"] = f"Conectat prin {api_url} (Docker host bridge)"
                        return result
                else:
                    return {"success": False, "error": f"Tip conexiune necunoscut: {connection_type}"}
            except httpx.ConnectError as e:
                errors.append(f"{api_url}: Nu s-a putut conecta - {e}")
                logger.warning(f"Connection failed to {api_url}: {e}")
                continue
            except httpx.TimeoutException as e:
                errors.append(f"{api_url}: Timeout - {e}")
                logger.warning(f"Timeout connecting to {api_url}: {e}")
                continue
            except httpx.HTTPStatusError as e:
                errors.append(f"{api_url}: HTTP {e.response.status_code} - {e.response.text[:200]}")
                logger.warning(f"HTTP error from {api_url}: {e}")
                continue
            except Exception as e:
                errors.append(f"{api_url}: {e}")
                logger.warning(f"Error connecting to {api_url}: {e}")
                continue

        # Build helpful error message
        error_msg = "Conexiunea a esuat.\n" + "\n".join(errors)
        if is_docker and re.search(r'(localhost|127\.0\.0\.1)', base_url):
            error_msg += (
                "\n\nSfat: Backend-ul ruleaza in Docker. "
                "Inlocuiti 'localhost' cu 'host.docker.internal' in URL "
                "(ex: http://host.docker.internal:11434). "
                "De asemenea, asigurati-va ca Ollama asculta pe 0.0.0.0 "
                "(setati OLLAMA_HOST=0.0.0.0 pe masina gazda)."
            )
        return {"success": False, "error": error_msg}

    # ========================
    # GET ENABLED APPS FOR CHAT MENU
    # ========================

    async def get_enabled_apps_for_chat(self, user_email: str = None) -> list:
        """Get applications that are enabled for AI chat (for frontend menu).

        FIX 2026-10-21 (SEC): filtrează după ACCESUL utilizatorului — nu mai
        arătăm aplicații la care user-ul nu are voie. Regulile (aceleași ca
        în list_applications):
        - admin / super-admin / agent: văd toate (admin lucrează cu orice);
        - user normal: `visibility='all'` sau acces explicit în
          ApplicationUserAccess.
        Fără user_email (apeluri vechi) → toate (comportament istoric, folosit
        doar din contextele de administrație).
        """
        result = await self.db.execute(
            select(AIApplicationConfig).where(AIApplicationConfig.enabled == True)
        )
        configs = result.scalars().all()

        # Filtrarea accesului: calculat o singură dată per apel
        viewer = None
        if user_email:
            u_result = await self.db.execute(
                select(User).where(User.email == user_email))
            viewer = u_result.scalar_one_or_none()

        is_privileged = False
        accessible_ids: set = set()
        if viewer is not None:
            is_privileged = bool(
                viewer.is_super_admin or viewer.role in ("admin", "agent"))
            if not is_privileged:
                from models import ApplicationUserAccess
                acc = await self.db.execute(
                    select(ApplicationUserAccess.application_id)
                    .join(User, User.id == ApplicationUserAccess.user_id)
                    .where(User.email == user_email)
                )
                accessible_ids = {row[0] for row in acc.fetchall()}

        apps = []
        for cfg in configs:
            app_result = await self.db.execute(
                select(Application).where(Application.id == cfg.application_id)
            )
            app = app_result.scalar_one_or_none()
            if not app or app.status != "active":
                continue
            if viewer is not None and not is_privileged:
                vis = getattr(app, 'visibility', 'all') or 'all'
                if vis != 'all' and app.id not in accessible_ids:
                    continue  # nu are acces — ascuns din meniul AI
            apps.append({
                "id": app.id,
                "name": app.name,
                "icon": app.icon,
                "description": app.description,
                "modules": cfg.modules or []
            })

        return apps

    # ========================
    # MESSAGE QUOTA MANAGEMENT
    # ========================

    async def _get_base_limit(self, role: str) -> int:
        """Get daily message limit based on user role from settings"""
        settings = await self._get_ai_settings_obj()
        if role in ('admin', 'super-admin'):
            return settings.quota_limit_admin if settings and settings.quota_limit_admin else 80
        return settings.quota_limit_user if settings and settings.quota_limit_user else 30

    async def _get_extension_amount(self) -> int:
        """Get extension amount from settings"""
        settings = await self._get_ai_settings_obj()
        return settings.quota_extension_amount if settings and settings.quota_extension_amount else 10

    async def _get_or_create_quota(self, user: User) -> AIMessageQuota:
        """Get or create today's quota record for a user.
        
        Always syncs base_limit with the current settings so that admin changes
        to quota_limit_user/admin take effect immediately (not just for new days).
        If the user already extended their quota today, base_limit is preserved
        to avoid invalidating the extension.
        """
        today = date.today()
        result = await self.db.execute(
            select(AIMessageQuota).where(
                AIMessageQuota.user_id == user.id,
                AIMessageQuota.quota_date == today
            )
        )
        quota = result.scalar_one_or_none()

        base_limit = await self._get_base_limit(user.role or 'user')

        if not quota:
            quota = AIMessageQuota(
                id=str(uuid.uuid4()),
                user_id=user.id,
                user_email=user.email,
                quota_date=today,
                messages_used=0,
                base_limit=base_limit,
                extended=False
            )
            self.db.add(quota)
            await self.db.flush()
        elif not quota.extended and quota.base_limit != base_limit:
            # Settings changed since record was created a€” apply new limit immediately
            quota.base_limit = base_limit
            await self.db.flush()

        return quota

    async def get_quota_status(self, user_email: str) -> dict:
        """Get current quota status for a user"""
        result = await self.db.execute(select(User).where(User.email == user_email))
        user = result.scalar_one_or_none()
        if not user:
            return {"error": "User not found"}
        
        quota = await self._get_or_create_quota(user)
        ext_amount = await self._get_extension_amount()
        current_limit = quota.base_limit + (ext_amount if quota.extended else 0)
        remaining = max(0, current_limit - quota.messages_used)
        
        return {
            "messages_used": quota.messages_used,
            "base_limit": quota.base_limit,
            "current_limit": current_limit,
            "remaining": remaining,
            "extended": quota.extended,
            "can_extend": not quota.extended,
            "extension_amount": ext_amount,
            "quota_date": str(quota.quota_date)
        }

    async def extend_quota(self, user_email: str) -> dict:
        """Extend quota by configurable amount (once per day)"""
        result = await self.db.execute(select(User).where(User.email == user_email))
        user = result.scalar_one_or_none()
        if not user:
            return {"error": "User not found", "success": False}
        
        quota = await self._get_or_create_quota(user)
        ext_amount = await self._get_extension_amount()
        
        if quota.extended:
            return {
                "error": "Ai folosit deja prelungirea pentru astazi",
                "success": False,
                "remaining": max(0, (quota.base_limit + ext_amount) - quota.messages_used)
            }
        
        quota.extended = True
        quota.updated_at = datetime.utcnow()
        await self.db.commit()
        
        current_limit = quota.base_limit + ext_amount
        remaining = max(0, current_limit - quota.messages_used)
        
        return {
            "success": True,
            "message": f"Ai primit {ext_amount} mesaje suplimentare!",
            "messages_used": quota.messages_used,
            "current_limit": current_limit,
            "remaining": remaining,
            "extended": True,
            "can_extend": False
        }

    async def _check_and_increment_quota(self, user_email: str) -> dict:
        """Check if user has remaining messages and increment counter. Returns status."""
        result = await self.db.execute(select(User).where(User.email == user_email))
        user = result.scalar_one_or_none()
        if not user:
            return {"allowed": False, "error": "User not found"}
        
        quota = await self._get_or_create_quota(user)
        ext_amount = await self._get_extension_amount()
        current_limit = quota.base_limit + (ext_amount if quota.extended else 0)
        
        if quota.messages_used >= current_limit:
            return {
                "allowed": False,
                "error": "Ai atins limita de mesaje pentru astazi.",
                "remaining": 0,
                "can_extend": not quota.extended,
                "messages_used": quota.messages_used,
                "current_limit": current_limit
            }
        
        quota.messages_used += 1
        quota.updated_at = datetime.utcnow()
        await self.db.flush()
        
        remaining = max(0, current_limit - quota.messages_used)
        return {
            "allowed": True,
            "remaining": remaining,
            "messages_used": quota.messages_used,
            "current_limit": current_limit,
            "can_extend": not quota.extended
        }
