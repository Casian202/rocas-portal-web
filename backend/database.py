from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.pool import NullPool
from sqlalchemy.orm import declarative_base
from config import settings

# SQLite (demo) nu suporta parametrii de pooling PostgreSQL; branching explicit.
_IS_SQLITE = settings.DATABASE_URL.startswith("sqlite")

if _IS_SQLITE:
    engine = create_async_engine(settings.DATABASE_URL, echo=settings.DEBUG, future=True)
else:
    engine = create_async_engine(
        settings.DATABASE_URL,
        echo=settings.DEBUG,
        future=True,
        pool_size=20,
        max_overflow=10,
        pool_pre_ping=True,
        pool_recycle=3600,
        pool_timeout=30,
    )

AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

Base = declarative_base()


async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


async def init_db() -> None:
    """Creează tabelele modelelor RoCas la boot (create_all).
    Instalarea reală (Postgres) poate rula migrări .sql suplimentare; demo folosește create_all."""
    import logging
    from pathlib import Path
    Path('./data').mkdir(parents=True, exist_ok=True)      # SQLite demo + storage
    try:
        from config import settings as _s
        Path(_s.STORAGE_DIR).mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    logger = logging.getLogger(__name__)
    try:
        import models  # noqa: F401 — înregistrează modelele în Base
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("init_db: tabele RoCas create/verificate")
        # migrări ușoare (SQLite + PG): coloane noi la tabele existente
        from sqlalchemy import text
        alters = [
            ('projects', 'llm_model', 'VARCHAR'),
            ('projects', 'is_public', 'BOOLEAN'),
            ('projects', 'published_date', 'DATETIME'),
            ('artifacts', 'batch_id', 'VARCHAR'),
            ('jobs', 'batch_id', 'VARCHAR'),
            ('projects', 'scene', 'JSON'),
        ]
        for table, col, typ in alters:
            try:
                await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {typ}"))
                logger.info("init_db: adăugat %s.%s", table, col)
            except Exception:
                pass  # coloana există deja
    except Exception as e:
        logger.warning("init_db: DB indisponibil la boot (%s) — continuă.", e)
