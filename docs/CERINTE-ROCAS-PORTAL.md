# Cerințe portal web — extrase din RoCasScan

Sursă: `RoCas-Portal/docs/plan/00-PLAN-ROCAS-SCAN.md` (v0.4, master plan RoCasScan,
aliat cu ADR-1..ADR-7 și deciziile D1–D5 ale ownerului). Documentul transpune doar
**porțiunea de web portal** într-un contract de livrare pentru acest site nou
(React + FastAPI), pe baza `aris-generator-web`. RoCasScan (desktop/iOS + pipeline GPU)
rămâne sistemul de referință — portalul NU îl re-implementează.

## R1 — Conturi & echipă privată (D1)
- `POST /api/rocas/auth/register`, `POST /api/rocas/auth/login` — JWT HS256 (12h demo).
- EmailStr, parolă min 8, hash bcrypt (passlib). Tabela `users`; 409 la e-mail duplicat.

## R2 — Proiecte (D5)
- CRUD `GET/POST/PUT/DELETE /api/rocas/projects` — doar owner; 404 pentru străini
  (non-divulganță, model RoCasScan).
- Per proiect: `llm_mode = off | local | cloud` (toggle LLM per proiect).

## R3 — Upload capture cu resume (ADR-2)
- Sesiuni chunked 8 MB: `init → chunk n → finalize | cancel`;
  `GET /api/rocas/upload/{id}` returnează chunk-urile lipsă (resume exact).
- Clientul calculează SHA-256 (WebCrypto) și îl declară la init/finalize.
- 413 la depășirea quota-ului global sau a plafonului per fișier.
- Conformitate: RoCasScan folosește tus (8 MB, resume) fallback S3 multipart presigned;
  portalul implementează aceeași semantică simplificată, fără S3.

## R4 — Joburi cu progres live (ADR-3)
- `finalize → 201 {upload, job}` — job auto-pornit; cozile `hi|default|bulk` (D2).
- Stages pipeline demo (etichetat „simulare”): 1/4 Segmentare (SAM2) → 2/4 Aliniere
  (COLMAP) → 3/4 Reconstrucție (OpenMVS) → 4/4 Consolidare mesh + texturi.
- Progres live SSE `GET /api/rocas/jobs/{id}/progress`; WebSocket (RoCasScan, ADR-3)
  e înlocuit aici de SSE (subset demo).
- `POST /api/rocas/jobs/{id}/cancel` — cerere de anulare onestă.

## R5 — Quota per utilizator (D1)
- `GET /api/rocas/auth/me → {user, quota:{used,limit}}`
  (used = artefacte + sesii active). Demo: 5 GB/user, 1 GB/fișier, configurabil ROCA_*.

## R6 — Artefacte + descărcare (ADR-3)
- `GET /api/rocas/projects/{id}/artifacts`; download
  `GET /api/rocas/artifacts/{id}/download` (FileResponse). Formate: STL, OBJ, GLB, PLY.

## R7 — Copilot LLM per proiect (D5 + ADR-6)
- `POST /api/rocas/projects/{id}/copilot/chat`; `llm_mode=off → 403`.
- `local|cloud`: dacă `ROCA_LLM_BASE_URL` există → apel OpenAI-compat cu prompt care
  obligă răspuns JSON (schema „rețetă”) validat `jsonschema`, altfel rețetă demo
  marcată `source:"demo"`. Istoric în `copilot_messages`; fără tool-uri libere.

## R8 — Registry dispozitive (ADR-3)
- `POST /api/rocas/devices`, `GET` (stare `online` dacă heartbeat < 2h),
  `POST /{id}/heartbeat`, `DELETE /{id}`. (RoCasScan real: lease 24h; demo 2h.)

## R9 (UI) — cerințe interfață
- Landing public + login + portal (dashboard, pagină proiect: Capturi/Joburi/Artefacte/
  Copilot/Dispozitive/Setări).
- Frumos, non-slop: albastru adânc + cyan, Space Grotesk/Inter, componente shadcn din
  bază, fără glow-uri decorative, fără emoji în copy.
- Viewer 3D (three.js): STL/GLB/OBJ/PLY cu OrbitControls.

## Nefăcute aici (afară din scope web)
Desktop capture, pipeline GPU real, arq/Redis, MinIO, push iOS, editorul R3F complet —
apartin aplicației RoCasScan; expuse aici prin statusuri/joburi demo marcate.
