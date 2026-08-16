"""Alembic migration runner for application startup."""

import asyncio
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.core.config.settings import settings
from app.core.database.session import engine
from app.core.logging.setup import get_logger

logger = get_logger(__name__)

ALEMBIC_INI = Path(__file__).resolve().parents[3] / "alembic.ini"
BASELINE_REVISION = "003_documents"


def _get_alembic_config() -> Config:
    cfg = Config(str(ALEMBIC_INI))
    cfg.set_main_option("sqlalchemy.url", str(settings.DATABASE_URL))
    return cfg


async def _table_exists(table_name: str) -> bool:
    async with engine.connect() as conn:
        result = await conn.execute(
            text("SELECT to_regclass(:name)"),
            {"name": f"public.{table_name}"},
        )
        return result.scalar() is not None


async def _alembic_version_exists() -> bool:
    return await _table_exists("alembic_version")


def _run_alembic(command_name: str, *args: str) -> None:
    cfg = _get_alembic_config()
    getattr(command, command_name)(cfg, *args)


async def run_migrations() -> None:
    """Apply Alembic migrations, stamping legacy create_all databases when needed."""
    has_core_tables = await _table_exists("tenants")
    has_alembic = await _alembic_version_exists()

    if has_core_tables and not has_alembic:
        logger.warning(
            "Database tables exist without Alembic history; stamping baseline revision",
            revision=BASELINE_REVISION,
        )
        await asyncio.to_thread(_run_alembic, "stamp", BASELINE_REVISION)

    await asyncio.to_thread(_run_alembic, "upgrade", "head")
    logger.info("Database migrations applied")
