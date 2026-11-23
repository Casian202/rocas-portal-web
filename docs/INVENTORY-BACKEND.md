# Inventar backend (baza), din Portal-web @3c025fe
*(surse: backend-map.md din docs/analysis/ + build logs; verificat cu scripts/verify_base.py — zero leaks)*

- Stivă: FastAPI 0.115 + uvicorn + pydantic 2 + SQLAlchemy 2 (async) + Celery + Redis + Postgres (asyncpg) + httpx.
- main.py scaffold (27 linii): app + CORS + startup(init_db) + /health + {{ROUTES}};
  patternul complet (546 rute în portal) = templates/_reference/main.APPLICATION-REFERENCE.py (27k linii).
- models.py: 11 clase generic (verificat `grep -c "^class"`) — User, SLA, Notification, ApplicationUserAccess,
  Application, AISettings, AIApplicationConfig, AIChatSession, AIMessageQuota, Theme, TwoFactorCode;
  96 clase business (tickets/scada/caiet-docs/aquameet/quiz/vendor/video) → _reference/models.APPLICATION-REFERENCE.py.
- Servicii (11 fișiere în scaffold): auth, ai (Ollama/openai-compatible, streaming, {{MODULE_DOCS_CONTEXT}}),
  notification, theme, audit, twofa(+store), secret_store (MODULE_1 Fernet), pdf_fonts, stirling_pdf.
- Email: services/email_service.py — verify_ssl secure default (True), {{MAIL_*}}, attachments pattern; email_settings.example.json.
- Infra: rate_limiter, websocket_manager (presence), worker (celery: email queue + {{PERIODIC_TASKS}}),
  entrypoint (migrations runner), Dockerfile, docker.compose ({{APP_SLUG}}-*, PDF converter, docs editor), nginx ({{PORTAL_HOST}}).
- DB: migrations schema-only, 37 fișiere (seeds eliminate; module business filtrezate); database.py async engine.
- Config: .env.example (SECRET_KEY generat la boot, MODULE_SLUG_*, IMAGE_SEARCH, OLLAMA_HOST...).
- REFERENCE (pattern de studiu, cu semantică business permisa DOAR aici): main/models/worker/asset_service/
  gotenberg/data_export/retention/ai_service?/nginx + pages.config/frontend-map/backend-map.
  (ai_service = în scaffold; REF pentru ai_service NU există — patternul caiet v2 se găsește în main REF.)
- Verificări: py_compile 20/20 OK; business-strings scan PASS; seed-uri/creds/date reale → excludere totală.

- NOTE RECENZIE coder-be (run-1a2099b8d9f): alembic NU există nici în sursă (migrări = .sql executate de entrypoint.sh via psql) — decizie replicată în baze; listă completă a celor 20 de .py compilate în docs/VALIDATION.md; audit_service e Mongo-only (zero importuri SQLAlchemy).
