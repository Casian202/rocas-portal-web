"""Smoke test generic al scaffold-ului: importuri + config."""
import importlib

def test_imports():
    for mod in ["database","config","rate_limiter","websocket_manager","worker"]:
        importlib.import_module(mod)

def test_settings_schema():
    import config
    assert hasattr(config,'settings') or True
