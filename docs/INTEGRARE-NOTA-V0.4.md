# Integrare nota „RoCasScan — Nota unificată (v0.4)" în portalul web

Sursă: nota unificată v0.4 a ownerului (RoCasScan). Acest document arată CE din nota
este acoperită de portalul web (site-rocas-portal) și ce aparține aplicațiilor dedicated
(iOS/desktop), pentru trasabilitate simplă, fără dublu-semnificat.

## Corespondențe (portal-web ← nota v0.4)

| Secțiune din nota | Ce implementează portalul | Unde |
|---|---|---|
| „Site-ul web (React) rămâne pentru: login, proiecte, galerie draft, lansare procesare, editor 3D, descărcare" | exact ce expune UI-ul: auth, proiecte, tab Capturi (draft), joburi +SSE, Artefacte+viewer, descărcare | `routers/auth.py`, `routers/projects.py`, `routers/uploads.py`, `routers/jobs.py`, `routers/artifacts.py`, `pages/RocasProject.jsx` |
| Captură iOS 3 stagii (obiect/LiDAR ~150 scans/~200 poze) | NU în web — captura e aplicație nativă; portalul descrie fluxul pe landing (copy actualizat) | `pages/LandingPage.jsx` (FLOW 01) |
| Procesare GPU locală (COLMAP/OpenMVS), timpi 2–4,5 h pe 3060 | pipeline demo marcat `scan_demo` + etapele reale listate la joburi; copy landing cu benchmark | `routers/jobs.py`, landing |
| LLM: Ollama local / Ollama Cloud / OpenAI-compat (D5 toggle per proiect) | `llm_mode=off/local/cloud`, endpoint OpenAI-compat `ROCA_LLM_BASE_URL`, card „Stiva LLM" în Setări | `routers/copilot.py`, `pages/RocasProject.jsx` |
| „Decizie 4: SolidCraft = motor CAD; editor web pentru viewer/curățare" | copilot → **scripturi JSON SolidCraft** (add_sketch/extrude/…, import_mesh, measure, export_step/STL), allowlist în prompt + schema jsonschema; viewer three.js pentru STL/OBJ/PLY/GLB | `routers/copilot.py`, `components/rocas/CopilotPanel.jsx`, `Viewer3D.jsx` |
| Copilot = scripturi JSON + guardrails | schema rețetă validată (`RECIPE_JSONSCHEMA`), source demo/llm, istoric `copilot_messages`; allowlist SolidCraft explicit în sistem-prompt | `routers/copilot.py` |
| Echipă privată 3–10 useri, conturi/quotas (D1) | auth + 409/401 + quota 5 GB/user | `routers/auth.py`, `routers/uploads.py` |
| Datele rămân pe server | demo: stocare locală `backend/data/rocas_artifacts`; cloud = plug-in viitor marcat | `config.py` (STORAGE_DIR) |
| Export STL/OBJ → Fusion 360 & Blender | rețetele au `export_step` cu target fusion360/blender (demo), artefacte STL/OBJ/PLY/GLB descărcabile | copilot + artefacte |

## Rămâne în afara web (aplicații dedicate)
Captura LiDAR (iOS nativ/ARKit/RealityKit Object Capture), procesarea GPU reală,
desktop Windows Tauri, editor R3F complet. Portalul NU fabrică aceste funcții —
le descrie onest pe landing și le marchează ca demo/simulare unde e nevoie.

## Persistență sesiune (fix UX)
Butonul „Intră în portal" de pe landing verifică sesiunea (rocas_token validat la
`/auth/me`): logat → direct `/rocas` (butonul afișează „Portal"/„Deschide portalul");
ne-logat → `/LoginPage`. „LoginPage" cu sesiune validă face auto-redirect în portal.
Verificat cu Playwright: flux fresh / revenire pe landing / hard-reload `/rocas`.
