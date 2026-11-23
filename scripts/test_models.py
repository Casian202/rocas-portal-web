#!/usr/bin/env python3
"""Gate SQLAlchemy mappers (recenzie coder-be pas 5): py_compile NU prinde relațiile rupte;
configure_mappers() DA. Rulează după ce .env există: python3 scripts/test_models.py"""
import sys, os
BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
os.chdir(BACKEND_DIR)  # .env se citeste relativ la CWD (pydantic-settings)
sys.path.insert(0, BACKEND_DIR)
from sqlalchemy.orm import configure_mappers
try:
    import models  # noqa: F401
    configure_mappers()
    classes=[n for n in dir(models) if n[0].isupper()]
    print(f"PASS: mappers configurează OK pe {len(classes)} clase ({', '.join(sorted(classes))})")
except Exception as e:
    print(f"FAIL: {e}")
    sys.exit(1)
