#!/usr/bin/env python3
"""Watchdog RoCasScan portal — RULEAZĂ ÎN CONTAINERUL aris-agents (scăpat de reaprul
de procese al tool-server-ului din open-terminal, care SIGKILLa originul ~45s).
Menține originul uvicorn :8110 (health-check + restart). Tunelul public e gestionat
de containerul hr-tunnel (restart policy Docker pe hostul 228).
Log: /data/dev/rocas-stack.log (≈ /home/user/rocas-stack.log în volumul open-terminal).
Rulare: docker exec -d aris-agents python3 /data/dev/site-rocas-portal/ops/watchdog.py
"""
import subprocess, time, urllib.request, os

APP_DIR = "/data/dev/site-rocas-portal/backend"
PG_URL = os.environ.get("ROCA_DATABASE_URL", "postgresql+asyncpg://rocas:rocasdemo123@172.20.0.1:54331/rocas")
PY_EXE = f"{APP_DIR}/.venv/bin/python"
LOG_PATH = "/data/dev/rocas-stack.log"

def ts():
    return time.strftime("%Y-%m-%d %H:%M:%S")

def say(msg):
    with open(LOG_PATH, "a", buffering=1) as f:
        f.write(f"[{ts()}] {msg}\n")

def api_ok():
    try:
        with urllib.request.urlopen("http://127.0.0.1:8110/health", timeout=5) as r:
            return r.status == 200 and b"RoCasScan" in r.read()
    except Exception:
        return False

def uvicorn_pids():
    """Detectare proces uvicorn (fără ps: /proc)."""
    pids = []
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                cmd = f.read().decode("utf-8", "ignore")
        except Exception:
            continue
        if "uvicorn" in cmd and "main:app" in cmd:
            pids.append(pid)
    return pids

def start_api():
    env = dict(os.environ)
    env["ROCA_DATABASE_URL"] = PG_URL
    subprocess.Popen(
        [PY_EXE, "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8110"],
        cwd=APP_DIR, env=env, stdout=open("/data/dev/rocas-api-aa.log", "ab"),
        stderr=subprocess.STDOUT, start_new_session=True,
        preexec_fn=lambda: os.umask(0),  # fișierele origin pot fi scrise și din alte containere
    )
    say("uvicorn pornit")
    for _ in range(20):
        time.sleep(1)
        if api_ok():
            break
    say(f"health dupǎ pornire: {'OK' if api_ok() else 'FAIL (încă încălzire)'}")

say("watchdog pornit (în aris-agents)")
while True:
    try:
        if not api_ok():
            say("health lipsa → restart origin")
            for pid in uvicorn_pids():  # curățenie: procese zombie parțiale
                try:
                    os.kill(int(pid), 15)
                except Exception:
                    pass
            time.sleep(2)
            start_api()
    except Exception as e:
        say(f"err: {e}")
    time.sleep(30)
