#!/usr/bin/env python3
"""Watchdog infra RoCasScan Web Portal — ține livi uvicorn :8110 + cloudflared tunnel rocas-portal.
Logare: /tmp/rocas-stack.log. Rulare: setsid nohup python3 ops/watchdog.py &
"""
import subprocess, time, urllib.request, os

APP_DIR = "/home/user/site-rocas-portal/backend"
VENV_UVICORN = f"{APP_DIR}/.venv/bin/uvicorn"
CF_BIN = "/home/user/bin/cloudflared"
LOG = open("/tmp/rocas-stack.log", "a", buffering=1)

def ts():
    return time.strftime("%Y-%m-%d %H:%M:%S")

def say(msg):
    LOG.write(f"[{ts()}] {msg}\n")

def api_ok():
    try:
        with urllib.request.urlopen("http://127.0.0.1:8110/health", timeout=4) as r:
            return r.status == 200
    except Exception:
        return False

def proc_running(needle):
    out = subprocess.run(["grep", "-c", needle, "/proc/net/tcp"], capture_output=True)
    return False  # verificăm simplu prin ps la necesar

def start_api():
    subprocess.Popen(
        [VENV_UVICORN, "main:app", "--host", "0.0.0.0", "--port", "8110"],
        cwd=APP_DIR, stdout=open("/tmp/rocas-api.log", "ab"),
        stderr=subprocess.STDOUT, start_new_session=True,
    )
    say("uvicorn pornit")

def start_cf():
    subprocess.Popen(
        [CF_BIN, "tunnel", "--config", "/home/user/.cloudflared/config-rocas.yml", "run", "rocas-portal"],
        stdout=open("/tmp/cloudflared-rocas.log", "ab"), stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    say("cloudflared pornit")

def cf_running():
    return not subprocess.run(["pgrep", "-x", "cloudflared"], capture_output=True).stdout.strip() == b""

def uvicorn_running():
    return not subprocess.run(["pgrep", "-f", ".venv/bin/uvicorn main:app"], capture_output=True).stdout.strip() == b""

say("watchdog pornit")
while True:
    try:
        if not (uvicorn_running() and api_ok()):
            # dacă procesul e dar health fails → restart curat
            if uvicorn_running():
                subprocess.run(["pkill", "-f", ".venv/bin/uvicorn main:app"], capture_output=True)
                time.sleep(2)
                say("uvicorn fără health → restart")
            if not api_ok():
                start_api()
                for _ in range(15):
                    time.sleep(2)
                    if api_ok():
                        break
                say(f"api {'OK' if api_ok() else 'NU RĂSPUNDE după restart'}")
        if not cf_running():
            start_cf()
    except Exception as e:
        say(f"err: {e}")
    time.sleep(45)
