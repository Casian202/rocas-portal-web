# RoCasScan — Web Portal (site-rocas-portal)

Portal web construit la cererea ownerului (Casian) pe baza `aris-generator-web`,
cu cerințele **web** extrase din master plan-ul RoCasScan:
`docs/CERINTE-ROCAS-PORTAL.md` (R1 conturi, R2 proiecte+lLM toggle, R3 upload chunked 8 MB
cu resume, R4 joburi demo cu progres SSE, R5 quota, R6 artefacte+download, R7 copilot LLM
per proiect, R8 dispozitive, R9 UI frumos non-slop + viewer 3D).

## Public fix (Cloudflare Tunnel) — https://rocas.casianhome.org
Tunel dedicat `rocas-portal` (ID `9b631ab8-9e6d-4987-9b06-19a8cabf7f7d`), adresa FIXĂ (nu se rotește ca serveo).
Config: `~/.cloudflared/config-rocas.yml` (ingress: rocas.casianhome.org + rocas.casianhome.ro → localhost:8110).
CNAME gestionat: `rocas.casianhome.org → 9b631ab8-....cfargotunnel.com` (zonă casianhome.org, cont Cloudflare din cert.pem).
Restartare tunel: `export PATH=$PATH:/home/user/bin && setsid nohup cloudflared tunnel --config /home/user/.cloudflared/config-rocas.yml run rocas-portal < /dev/null > /tmp/cloudflared-rocas.log 2>&1 &`
Notă: zona publică `rocas.casianhome.ro` ( NXDOMAIN momentan) este deja prezentă în ingress — activează-te cu `cloudflared tunnel route dns -f rocas-portal rocas.casianhome.ro` după ce zona .ro e legată la cont.

## Rulare locală
```bash
# backend (SQLite demo)
cd backend && python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt && cp .env.example .env  # setează ROCA_SECRET_KEY
uvicorn main:app --port 8110

# frontend
cd frontend && npm install && npm run dev   # proxy /api → 8110
```

## Notă demo
Pipeline-ul de procesare din portal (SAM2/COLMAP/OpenMVS/consolidare) este **simulat** la
nivel de job (etichetat `scan_demo` + „simulare” în UI). Procesarea reală aparține aplicației
RoCasScan (GPU local).
