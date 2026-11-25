# A.R.I.S. Agents — Orchestrare, Skilluri și Tools

> Document de referință pentru orchestrarea agenților A.R.I.S. în cadrul proiectului
> **RoCasScan Web Portal** (`site-rocas-portal`) și al tuturor site-urilor generate din
> `aris-generator-web`.

---

## 1. Orchestrator (MCP Server: `aris-agents`)

Orchestratorul rulează ca MCP server pe `http://127.0.0.1:8100` în containerul `aris-agents`. Toate tool-urile write au flag *requires_approval* (confirmare de la utilizator).

### Tool-uri read (safe)
| Tool | Descriere |
|------|-----------|
| `aris-agents_list_agents` | Listează agenții: id, nume, rol, model, skilluri |
| `aris-agents_list_skills` | Skilluri disponibile pe server |
| `aris-agents_get_skill` | Citește skill complet (text integral) |
| `aris-agents_search_skills` | Caută skill după cuvinte-cheie |
| `aris-agents_get_runs` | Run-uri recente (status, project, agent) |
| `aris-agents_get_run` | Detaliu run: fiecare step cu model, tokens, verdict |
| `aris-agents_get_feed` | Event feed (sys, assign, git, err, fs) |
| `aris-agents_get_git_status` | Branch, dirty files, commits pentru un repo |

### Tool-uri write (requires_approval)
| Tool | Descriere |
|------|-----------|
| `aris-agents_assign_task` | Pornește un run: un agent lucrează un task |
| `aris-agents_send_message` | Notează pe un run existent (feedback pentru agent) |
| `aris-agents_cancel_run` | Anulează un run |
| `aris-agents_set_agent_skills` | Înlocuiește skillurile unui agent |
| `aris-agents_git_commit` | Commit pentru un repo (paths opțional) |
| `aris-agents_terminal_exec` | Comandă shell în containerul owner al repo-ului |

### REST API (curl din container `aris-agents`, port 8100)
| Endpoint | Metodă | Descriere |
|----------|--------|-----------|
| `/api/v1/runs` | POST | Creează run (agent_id, task, project_id, total_steps) |
| `/api/v1/projects/{id}` | POST | Actualizează proiect (progress, desc) |
| `/api/v1/projects/{id}/runs` | GET | Run-urile proiectului |
| `/api/v1/projects/{id}/runs` | POST | Creează run pentru proiect |
| `/api/v1/agents` | GET | Lista agenților |
| `/api/v1/feed` | GET | Event feed complet |
| `/api/v1/git/status?repo=...` | GET | Status git pentru repo |

---

## 2. Agenți disponibili

| Agent | Rol | Skills implicite | Model |
|-------|-----|-----------------|-------|
| `orchestrator` | Orchestrează totul | chief-of-staff, rocas-scan-dev | deepseek-v4.1-flash |
| `coder-fe` | Frontend React | modern-web-guidance, unslop, accessibility, code-review-discipline | deepseek-v4.1-flash |
| `coder-be` | Backend FastAPI | zero-hallucination-coder, code-review-discipline, rocas-scan-dev | deepseek-v4.1-flash |
| `tester` | QA + Playwright | webapp-testing, interface-parity-checker | glm-5.3-flash |
| `verify-agent` | Verifică cerințe | webapp-testing, interface-parity-checker | glm-5.3-flash |
| `git-agent` | Commituri git | commit-craft | gemma4:cloud |

---

## 3. Skilluri A.R.I.S. (server)

Toate skillurile sunt disponibile pentru orice agent și pot fi atașate cu `set_agent_skills`.

### Skilluri Dev / Cod
| Skill | Rol | Timp de citire |
|-------|-----|---------------|
| `zero-hallucination-coder` | Ciclu disciplinat 5 faze (Discuss → Map → Decompose → Execute → Verify) | ~15 min |
| `code-review-discipline` | Cum să revizuiască o schimbare (reguli + checklist) | ~5 min |
| `modern-web-guidance` | Best practices web actuale (HTML/CSS/JS, performance) | ~10 min |
| `unslop` | Transformă AI-slop în design intenționat (spacing→color→copy→type→details) | ~10 min |
| `debug-first` | Diagnosticează cauza înainte de schimbare | ~5 min |
| `ship-checklist` | Verificări înainte de "done" | ~3 min |
| `commit-craft` | Conventional commits pentru repo-uri Casian | ~3 min |
| `rocas-scan-dev` | Context dev complet RoCasScan (repo, stare, reguli) | ~20 min |
| `website-generator` | Fluxul site generator (seed→implementare→QA→livrare) | ~15 min |
| `accessibility` | WCAG 2.2 AA audit | ~10 min |

### Skilluri Security
| Skill | Rol |
|-------|-----|
| `ai-llm-security` | LLM Security |
| `application-security` | Web API & AppSec |
| `endpoint-hardening` | Endpoint Hardening |
| `grc-data-protection` | GRC & Data Protection |
| `zero-trust` | Zero Trust Network |
| `red-team` | Red Team |
| `recon-osint` | OSINT & Recon |

### Skilluri Infra & DevOps
| Skill | Rol |
|-------|-----|
| `containers-kubernetes` | Containers & K8s |
| `devsecops-supply-chain` | DevSecOps |
| `incident-response` | IR & Forensics |
| `cloud-security` | Cloud Security (AWS/Azure/GCP) |
| `firmware-uefi` | Firmware / UEFI / Hardware |

### Skilluri Design & UX
| Skill | Rol |
|-------|-----|
| `frontend-design` | Design vizual (tipografie, spacing, culoare) |
| `interface-parity-checker` | Verifică paritatea între design și implementare |
| `design-product-ui` | Design & Product UI |
| `ai-llm-security` | LLM Security |
| `find-animation-opportunities` | Caută locuri care merită animate |
| `ui-styling` | UI Styling (shadcn + Tailwind) |

### Skilluri Document / Content
| Skill | Rol |
|-------|-----|
| `one-small-step` | Task → acțiune clară |
| `chief-of-staff` | Triage comunicări (email/Slack/LINE/Messenger) |
| `internal-comms` | Comunicări interne |
| `doc-coauthoring` | Co-autorare docuri |
| `brand` | Brand voice + identitate vizuală |
| `humanizer` | Rescriere AI-slop în text natural |
| `cto-advisor` | Decizii de arhitectură (ADR) + tech-debt |
| `grill-me` | Interview de stress-test plan |
| `grilling` | Grilling interactiv |
| `algorithmic-art` | Artă generativă cu p5.js |

---

## 4. Orchestration Patterns

### Pattern 1: Audit (Tester + Verify)
```
assign_task(tester, task, project_id, total_steps=1)     → verdict QA
assign_task(verify-agent, task, project_id, total_steps=1) → verdict acceptanță
get_run(run_id) → înlocuiește run-urile
```
**Exemplu:** Audit UI (R1-R9), verificare console CLEAN, verificare consistentă.

### Pattern 2: Code Review (Coder + Git)
```
assign_task(coder-fe, task, project_id)   → sugestii UI
assign_task(code-be, task, project_id)    → sugestii API
git_agent → commit prin MCP
```
**Exemplu:** Review la un component nou, verificare convențional commits.

### Pattern 3: Implementation (Coder, cu orchestrator ca mâini)
> ⚠️ **Limitare cunoscută:** agentii NU aplica cod în repo (harnessul nu aplică output).
> Orchestratorul (A.R.I.S.) este "mâinile" care aplică codul, pe baza verdicturilor de la
> agenți. Agenții returnează cod/recomandări, orchestratorul le aplică cu run_command.

---

## 5. Limitări cunoscute

| Limitare | Impact |
|----------|--------|
| Agentii nu aplică cod în repo | Orchestratorul aplică codul pe boxă cu run_command |
| Verifier nu poate citi fișiere | Returnează VERDICT bazat pe descriere — nu poate fi ACCEPTED | 
| Harness nu aplică patches | Codul generat de agent este doar text în step preview |
| Agentii rulează în alt container | Nu au access direct la /home/user/site-rocas-portal |
| Repo-cwd MCP resolution broken | get_git_status → "Cwd must be an absolute path" (nu este blocant) |
| CF CDN cachează .js | Pentru deploy la motor: folosește NUME NOU de fișier |
| postMessage cross-origin | Folosește '*' pentru target în loc de URL specific |

---

## 6. Best Practices

1. **Agentii pentru QA/verdicturi** — nu pentru implementare (limitarea apply)
2. **Implementarea pe boxă** de orchestrator cu run_command (deterministic)
3. **Skillurile la agenți** — set_agent_skills cu lista relevantă (fără skilluri nefolosite)
4. **Mâini pe boxă**: orchestratorul rulează cod cu run_command (deterministic)
5. **Console CLEAN** — ErrorBoundary pe App, FMSAL = 0, themes = 0, WS = 0
6. **Dark theme** — PortalLayout + toate paginile portal cu bg-slate-900/80 + text-slate-200
7. **Light theme** — Landing public (bg-white + text-slate-900)
8. **CF tunnel** — rocas.casianhome.org + solidcraft.casianhome.org (ingress hr-demo)
9. **Git commits** — agent git-agent cu commit-craft + conventional commits
10. **Dovezi** — Playwright screenshots + backend artifact counts + STEP file content

---

## 7. Structura proiectului

```
/home/user/site-rocas-portal/
├── frontend/               # React SPA (Vite, shadcn, Tailwind)
│   ├── src/
│   │   ├── pages/          # LandingPage, RocasLoginPage, RocasPortal,
│   │   │                   #  RocasProject, SolidCraftProiectare, VitrinaPublica
│   │   ├── components/rocas/  # PortalLayout, Uploader, JobProgress,
│   │   │                   #  CopilotPanel, DeviceRegistry, Viewer3D, SolidCraftStudio,
│   │   │                   #  ModelPicker, VitrinaGallery, AdminPanel
│   │   ├── api/            # apiClient.js, rocas.js
│   │   ├── lib/            # AuthContext, WebSocketContext, SiteSettingsContext
│   │   └── pages.config.js
│   ├── dist/               # Build production (served by rocas-origin)
│   ├── public/img/         # Imagini generate (hero, capture, mesh, CAD, copilot, workflow)
│   └── vite.config.js      # Proxy /api → origin :8111
├── backend/                # FastAPI (SQLite demo + Postgres asyncpg)
│   ├── main.py             # SPA fallback + mounts + routers
│   ├── config.py           # Settings (ROCA_ prefix, .env)
│   ├── database.py         # SQLAlchemy async engine + init_db + migrări
│   ├── models.py           # User, Project, UploadSession, Job, Artifact, Device, CopilotMessage...
│   ├── routers/            # auth, projects, uploads, jobs, artifacts, devices, copilot, llm_models, capture, admin, public, solidcraft, themes, settings_scaffold
│   ├── schemas/            # rocas.py (Pydantic)
│   ├── services/           # step_writer.py (STEP AP214 facet B-REP)
│   ├── tests/              # test_contract_rocas.py (14/14 PASS)
│   └── data/               # SQLite demo + storage artefacts
├── ops/                    # watchdog.py (auto-restart uvicorn+cloudflared)
├── docs/                   # CERINTE-ROCAS-PORTAL.md, INTEGRARE-NOTA-V0.4.md
└── contracts/              # PLACEHOLDERS.md (goli din scaffold - obligatoriu)
```

---

## 8. Infrastructură (container)

| Container | Rol | Port |
|-----------|-----|------|
| `rocas-origin` | FastAPI origin (PG asyncpg) | 8111 |
| `rocas-pgtest` | Postgres 16 (asyncpg) | 54331 |
| `solidcraft-engine` | nginx:alpine (motor web) | 7400:80 |
| `hr-tunnel` | cloudflared (ingress rocas + solidcraft + hr) | — |
| `hr-port-proxy` | Port proxy pentru HR | 8130 |
| `aris-agents` | MCP orchestrator | 8100 |
| `open-terminal` | Tool server (bash, FS, git, playwright) | — |
| `open-webui` | OpenWebUI | — |

---

## 9. Deploi & Restart

### Pornire toate serviciile RoCas
```bash
docker start rocas-origin rocas-pctest solidcraft-engine
```

### Restart origin (rularea pe boxă a originului RoCas)
```bash
docker exec -d aris-agents sh -c "cd /data/dev/site-rocas-portal/backend && ROCA_DATABASE_URL='postgresql+asyncpg://rocas:rocasdemo123@172.20.0.1:54331/rocas' exec ./.venv/bin/python -m uvicorn main:app --host 0.0.0.0 --port 8110 >> /data/dev/rocas-api-aa.log 2>&1"
```

### Build + Deploy Frontend
```bash
cd /home/user/site-rocas-portal/frontend && npx vite build
docker cp dist/. rocas-origin:/data/site-rocas-portal/frontend/dist/
docker restart rocas-origin
```

### Build + Deploy Motor SolidCraft
```bash
cd /home/user/solidcraft-engine
node_modules/.bin/esbuild --bundle src/app.js --outfile=dist/engine.js --format=iife --minify=false --tree-shaking=false
docker cp dist/. solidcraft-engine:/usr/share/nginx/html/
docker restart solidcraft-engine
```

### Restart tunel cloudflared (ingress update)
```bash
docker restart hr-tunnel
```

---

*Acest document este menținut de A.R.I.S. orchestrator. Ultima actualizare: 24 nov. 2026.*
