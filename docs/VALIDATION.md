# Registrul de validare A.R.I.S. Generator Web

| Verificare | Rezultat | Dovada |
|---|---|---|
| Zero business-strings în cod (scaffold) | PASS | `python3 scripts/verify_base.py` (pattern: aquatim/aquaflow/aquakeys/scada/caiet/aquameet/base44/unsplash/Timișoara/webcon) |
| py_compile backend | 20/20 OK | glob backend/**/*.py — main, models, database, config, rate_limiter, websocket_manager, worker + 9 services + tests smoke |
| models.py — clase + FK integrity | OK | 11 clase generic, 0 referințe Ticket/ConfigurationItem; SLA.priority → String + {{SLA_PRIORITY_ENUM}} |
| Placeholder registry vs cod | 30 placeholder-e / 73 apariții | docs/PLACEHOLDERS.md (registru automat) |
| Import-scan → package.json | completat (+41 deps, versiuni verbatim sursă) | docs/import-scan.json |
| npm install pe scaffold | 463 packages / 22s, exit 0 | /tmp/npm-install.log |
| **vite build pe site generat** | **PASS — 1110 module, 2.68s, dist 7+ fișiere (index 305.79 kB gzip 95 kB)** | /home/user/demo-site (organizație-demo: DemoLab, placeholders completate: ORG_NAME/ORG_SLUG/TOKEN_KEY/PROFILE_ENDPOINT/APP_NAME) |
| MSAL/Entra ID | pluggable, opt-in (VITE_AZURE_CLIENT_ID) | frontend/src/lib/msalConfig.js (env-driven, generic — citire fără secrete) |
| Toaster (sonner) | montat în main.jsx (review FE #1 → fix 7233db3) | src/main.jsx |
| Business FK-uri în models | eliminate (review BE pas 2 → fix 30bcd4e) | backend/models.py |

Demo-ul din validare poate fi resincronizat oricând: cp -r frontend/* demo-site + npm install + npm run build.

## Fișierele .py compilate (numitor explicit, recenzie pas 3)
config.py, database.py, main.py, models.py, rate_limiter.py, websocket_manager.py, worker.py,
schemas/__init__.py, tests/test_smoke.py,
services/: ai_service, audit_service, auth_service, email_service, notification_service,
pdf_fonts, secret_store, stirling_pdf_service, theme_service, twofa_service, twofa_store — **20 fișiere**.

## Decizie migrații (recenzie pas 4)
alembic.ini/migrations/env.py NU există nici în sursa Portal-web (verificat: ls backend/alembic* → No such file).
Patternul real: entrypoint.sh rulează .sql din migrations/ via psql — baza replică același pattern (37 schema-only).

## modele — număr exact (recenzie pas 1)
11 clase: User, SLA, Notification, Application, TwoFactorCode, ApplicationUserAccess, AISettings,
AIApplicationConfig, AIChatSession, AIMessageQuota, Theme (AuditLog NU e model SQLAlchemy — auditul e MongoDB-only
prin services/audit_service.py, best-effort, fără blocare).

## Recenzie finală coder-be (pas 5, run-1a2099b8d9f) — integrat
„Acoperirea modelelor nu se poate închide pe compilare — gate-ul real e maparea SQLAlchemy.” → **implementat**:
`scripts/test_models.py` (configure_mappers()). Rezultat LIVE: **PASS — mappers configurează OK** pe scaffold
(+ boot QA uvicorn cu create_all reușit = dovadă runtime dublă). Obligatoriu la fiecare generator nou.
