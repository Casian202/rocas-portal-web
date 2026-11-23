import os

os.environ.setdefault("ROCA_DATABASE_URL", "sqlite+aiosqlite:///./data/test_rocas.db")
os.environ.setdefault("ROCA_SECRET_KEY", os.urandom(32).hex())
os.environ.setdefault("ROCA_UPLOAD_CHUNK_SIZE", "4096")          # QA: chunk-uri mici
os.environ.setdefault("ROCA_JOB_DEMO_TICK_SECONDS", "0.05")      # QA: job demo rapid
os.environ.setdefault("ROCA_QUOTA_BYTES", str(50 * 1024 * 1024))
os.environ.setdefault("ROCA_MAX_FILE_BYTES", str(5 * 1024 * 1024))
