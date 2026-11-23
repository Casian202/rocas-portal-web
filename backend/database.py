from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from config import settings

# Create async engine with optimized connection pooling
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    future=True,
    # Performance optimizations
    pool_size=20,              # Base connections per worker
    max_overflow=10,           # Extra connections on peak load
    pool_pre_ping=True,        # Check connection health before use
    pool_recycle=3600,         # Recycle connections after 1 hour
    pool_timeout=30,           # Wait max 30s for a connection
)

# Create session factory
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False
)

# Base class for models
Base = declarative_base()

# Dependency for FastAPI
async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


async def init_db() -> None:
    """Scaffold: creează tabelele pentru modelele importate (create_all).
    Patternul REAL per proiect: migrări .sql executate de entrypoint.sh (psql).
    Tolerează absența DB la boot (demo/QA fără Postgres): log warning + continuă."""
    import models  # noqa: F401 — asigură înregistrarea modelelor în Base
    import logging
    logger = logging.getLogger(__name__)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("init_db: tabele create/verificate")
    except Exception as e:  # pragma: no cover — DB opțional în scaffold
        logger.warning("init_db: DB indisponibil la boot (%s) — continuă fără create_all; instalarea reală folosește migrările .sql", e)
