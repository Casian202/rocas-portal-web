"""Teste contract RoCas portal (R1..R8) — rulate cu TestClient la QA."""
import time
import hashlib
import pytest
from fastapi.testclient import TestClient

from main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _auth(client, email="casian@rocasdemo.dev"):
    r = client.post("/api/rocas/auth/register", json={
        "email": email, "full_name": "Casian Test", "password": "parola-demo-123"})
    if r.status_code == 409:
        r = client.post("/api/rocas/auth/login", json={
            "email": email, "password": "parola-demo-123"})
    assert r.status_code in (200, 201), r.text
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _project(client, headers, name="Proiect QA"):
    r = client.post("/api/rocas/projects", json={"name": name, "llm_mode": "local"},
                    headers=headers)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["app"] == "RoCasScan Web Portal"


def test_register_duplicate_409(client):
    heads = _auth(client, "dup@rocasdemo.dev")
    r = client.post("/api/rocas/auth/register", json={
        "email": "dup@rocasdemo.dev", "full_name": "X Y", "password": "parola-demo-123"})
    assert r.status_code == 409


def test_projects_crud_and_isolation(client):
    heads = _auth(client, "crud@rocasdemo.dev")
    pid = _project(client, heads)
    r = client.get("/api/rocas/projects", headers=heads)
    assert r.status_code == 200 and any(p["id"] == pid for p in r.json())
    # patch llm_mode (D5)
    r = client.patch(f"/api/rocas/projects/{pid}", json={"llm_mode": "cloud"}, headers=heads)
    assert r.status_code == 200 and r.json()["llm_mode"] == "cloud"
    # 404 pentru alt user (non-divulganță)
    heads2 = _auth(client, "alt@rocasdemo.dev")
    r = client.get(f"/api/rocas/projects/{pid}", headers=heads2)
    assert r.status_code == 404
    r = client.delete(f"/api/rocas/projects/{pid}", headers=heads)
    assert r.status_code == 204


def test_upload_chunked_finalize_job_sse(client):
    heads = _auth(client, "upload@rocasdemo.dev")
    pid = _project(client, heads, "Proiect Upload")
    payload = b"A" * 10000 + b"B" * 10000  # 20 KB → 5 chunk-uri @4096
    sha = hashlib.sha256(payload).hexdigest()
    r = client.post(f"/api/rocas/upload/{pid}/init",
                    json={"filename": "scan_test.stl", "size_bytes": len(payload), "sha256": sha},
                    headers=heads)
    assert r.status_code == 201, r.text
    up = r.json()
    assert up["chunk_size"] == 4096 and len(up["missing_chunks"]) == 5
    # trimitem in ordine inversa chunk 4..0 ca să testăm resume-ul
    for n in [4, 3, 2, 1, 0]:
        lo = n * 4096
        chunk = payload[lo:lo + 4096]
        r = client.put(f"/api/rocas/upload/{up['id']}/chunks/{n}", content=chunk,
                       headers={**heads, "Content-Type": "application/octet-stream"})
        assert r.status_code == 200, r.text
    r = client.post(f"/api/rocas/upload/{up['id']}/finalize", headers=heads)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["artifact"]["format"] == "stl"
    job = body["job"]
    # SSE progres live (ADR-3 subset): primul eveniment vine repede
    with client.stream("GET", f"/api/rocas/jobs/{job['id']}/progress", headers=heads,
                       timeout=10.0) as resp:
        assert resp.status_code == 200
        first = None
        for line in resp.iter_lines():
            if line.startswith("data:"):
                first = line
                break
        assert first and '"status"' in first
    # jobul demo se termină în ~60 tickuri *0.05s = 3s; așteptăm final
    for _ in range(40):
        r = client.get(f"/api/rocas/jobs/{job['id']}", headers=heads)
        if r.json()["status"] in ("succeeded", "cancelled", "failed"):
            break
        time.sleep(0.25)
    assert r.json()["status"] == "succeeded"
    # artefacte: capture + mesh demo
    r = client.get(f"/api/rocas/projects/{pid}/artifacts", headers=heads)
    kinds = sorted(a["kind"] for a in r.json())
    assert "capture" in kinds
    # descărcare artefact capture
    art = next(a for a in r.json() if a["kind"] == "capture")
    r = client.get(f"/api/rocas/artifacts/{art['id']}/download", headers=heads)
    assert r.status_code == 200 and r.content == payload


def test_quota_enforced(client):
    heads = _auth(client, "quota@rocasdemo.dev")
    pid = _project(client, heads, "Proiect Quota")
    big = 6 * 1024 * 1024  # 6 MB > MAX_FILE (5 MB QA)
    r = client.post(f"/api/rocas/upload/{pid}/init",
                    json={"filename": "big.stl", "size_bytes": big}, headers=heads)
    assert r.status_code == 413


def test_copilot_off_403_and_demo_recipe(client):
    heads = _auth(client, "copilot@rocasdemo.dev")
    pid = _project(client, heads, "Proiect Copilot")
    # llm_mode 'local' din _project → but force off:
    client.patch(f"/api/rocas/projects/{pid}", json={"llm_mode": "off"}, headers=heads)
    r = client.post(f"/api/rocas/projects/{pid}/copilot/chat",
                    json={"prompt": "curateneie mesh"}, headers=heads)
    assert r.status_code == 403
    client.patch(f"/api/rocas/projects/{pid}", json={"llm_mode": "local"}, headers=heads)
    r = client.post(f"/api/rocas/projects/{pid}/copilot/chat",
                    json={"prompt": "vreau mesh impermeabil curat"}, headers=heads)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["source"] in ("demo", "llm")
    assert body["recipe"]["steps"] and body["recipe"]["steps"][0]["tool"]


def test_devices_registry(client):
    heads = _auth(client, "dev@rocasdemo.dev")
    r = client.post("/api/rocas/devices", json={"name": "Laptop studio", "platform": "desktop"},
                    headers=heads)
    assert r.status_code == 201
    dev_id = r.json()["id"]
    r = client.post(f"/api/rocas/devices/{dev_id}/heartbeat", headers=heads)
    assert r.status_code == 200 and r.json()["status"] == "online"
    r = client.get("/api/rocas/devices", headers=heads)
    assert any(d["id"] == dev_id for d in r.json())

def test_llm_models_endpoint(client):
    heads = _auth(client, "models@rocasdemo.dev")
    r = client.get("/api/rocas/llm/models", headers=heads)
    assert r.status_code == 200, r.text
    body = r.json()
    assert "local" in body and "cloud" in body

def test_project_llm_model_roundtrip(client):
    heads = _auth(client, "model@rocasdemo.dev")
    r = client.post("/api/rocas/projects", json={
        "name": "P model", "llm_mode": "local", "llm_model": "qwen2.5:7b"}, headers=heads)
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    r = client.get(f"/api/rocas/projects/{pid}", headers=heads)
    assert r.json().get("llm_model") == "qwen2.5:7b"
    r = client.patch(f"/api/rocas/projects/{pid}", json={"llm_model": "gpt-4o-mini"}, headers=heads)
    assert r.json().get("llm_model") == "gpt-4o-mini"

def test_capture_batch_flow(client):
    heads = _auth(client, "scaner@rocasdemo.dev")
    pid = _project(client, heads, "P scanare")
    frames = [f"frame{i}".encode().hex() for i in range(3)]
    r = client.post(f"/api/rocas/capture/{pid}/batch", json={
        "name": "Scanare UI", "kind": "auto", "frames_b64": frames}, headers=heads)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["batch"]["frame_count"] == 3 and body["job"]["status"] in ("queued", "running")

def test_admin_settings_authz(client):
    heads = _auth(client, "admin@rocasdemo.dev")
    r = client.get("/api/rocas/admin/settings/solidcraft", headers=heads)
    assert r.status_code == 200, r.text
    assert "engine_url" in r.json()["value"]

def test_public_vitrina_gating(client):
    heads = _auth(client, "vitrine@rocasdemo.dev")
    pid = _project(client, heads, "P public")
    before = [i["name"] for i in client.get("/api/rocas/public/vitrina").json()]
    client.patch(f"/api/rocas/projects/{pid}", json={"is_public": True}, headers=heads)
    after = [i["name"] for i in client.get("/api/rocas/public/vitrina").json()]
    assert "P public" in after and "P public" not in before


def test_scene_save_load(client):
    heads = _auth(client, "scena@rocasdemo.dev")
    pid = _project(client, heads, "P scena")
    scene = {"script": {"name": "Script SolidCraft", "steps": [{"tool": "import_mesh"}]}}
    r = client.put(f"/api/rocas/projects/{pid}/scene", json=scene, headers=heads)
    assert r.status_code == 200 and r.json()["saved"] is True
    r = client.get(f"/api/rocas/projects/{pid}/scene", headers=heads)
    assert r.status_code == 200 and r.json()["scene"]["script"]["name"] == "Script SolidCraft"
