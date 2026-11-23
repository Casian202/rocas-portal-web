"""
Scaffold generi A.R.I.S. — FastAPI app entry.
Endpoints: vezi templates/_reference/main.APPLICATION-REFERENCE.py (patternul complet din Portal-web:
auth, users, theme/settings, AI chat SSE, notifications, upload/assets, ws) — copiaza sectiunile necesare
per proiect si foloseste serviciile din backend/services/ ca dependinte.
Placeholder: {{APP_NAME}}, {{ORG_NAME}} — completate la generare.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from config import settings
from database import engine, Base, init_db

app = FastAPI(title="{{APP_NAME}} API", version="0.1.0")

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

@app.on_event("startup")
async def startup():
    # pattern REAL: main.APPLICATION-REFERENCE.py — init DB, migratii, teme, AI settings
    await init_db()

@app.get("/health")
async def health():
    return {"status": "ok", "app": "{{APP_NAME}}"}

# {{ROUTES}} — includeti routerele per proiect aici (pattern: reference)
