"""
src/core/database.py

WHY: Gestiona la conexión a base de datos con SQLAlchemy async.
      Provee session factory y engine como dependencias inyectables.
      Separado de modelos para evitar imports circulares.

Responsabilidad única: crear y gestionar engine + sesiones de BD.
NO hace: definir modelos, lógica de negocio, migraciones.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator

from sqlalchemy import MetaData
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from src.core.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()

# WHY (ecosistema CCV): un Postgres compartido (`ccv_ecosystem_db`) con un
# schema por módulo, en vez de bases de datos separadas por módulo — permite
# FKs reales entre módulos (ej. ventas.tarjetas.cliente_id -> taller.clientes.id,
# ver DEPLOY.md) sin colisionar nombres de tabla que ya se repiten entre
# repos hermanos (`usuarios`, `vehiculos`). "taller" es el nombre de este
# módulo dentro del ecosistema — NO cambiar sin coordinar migraciones con
# los demás módulos (ventas, marketing, administrativo, calidad).
#
# NOTE: los FKs *dentro* de este mismo repo (la inmensa mayoría) siguen
# escritos sin prefijo de schema (ej. ForeignKey("clientes.id")) — SQLAlchemy
# resuelve el nombre de tabla contra el schema de su propia MetaData
# automáticamente. Solo los FKs que cruzan hacia OTRO módulo (ver
# Vehiculo.origen_venta_id) necesitan el prefijo explícito
# ("ventas.vehiculos.id").
#
# NOTE: en tests, Base.metadata.schema se limpia a None (ver
# tests/conftest.py) porque SQLite no soporta este namespacing sin ATTACH
# DATABASE manual — los tests siguen corriendo contra SQLite en memoria.
TALLER_SCHEMA = "taller"

# WHY: crear el schema (CREATE SCHEMA) no alcanza — las migraciones
# históricas (op.create_table sin calificar, igual que en todo el repo) y
# cualquier SQL crudo aterrizan en el primer schema del `search_path` de la
# conexión, que por default en Postgres es "public", no "taller". Fijar
# search_path a nivel de conexión (no de rol de Postgres, para que funcione
# igual aunque varios módulos compartan el mismo rol en dev local) asegura
# que TODO — ORM, Alembic, SQL crudo — resuelva contra "taller" primero sin
# tener que calificar cada tabla a mano. "public" queda como fallback por si
# algo (una extensión, etc.) vive ahí. Solo aplica contra Postgres —
# asyncpg no reconoce este connect_arg y SQLite (dev local, taller.db) no
# tiene este concepto.
_connect_args: dict = {}
if settings.DATABASE_URL.startswith("postgresql"):
    _connect_args = {"server_settings": {"search_path": f"{TALLER_SCHEMA},public"}}

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.LOG_LEVEL == "DEBUG",
    pool_size=10,
    max_overflow=20,
    connect_args=_connect_args,
)

async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """
    WHY: Base declarativa compartida por todos los modelos.
         Centralizar aquí permite agregar metadata común en el futuro.
    """

    # WHY: SQLite (dev local, taller.db) no soporta este namespacing sin
    # ATTACH DATABASE manual — "taller.usuarios" se interpreta como una base
    # de datos adjunta llamada "taller", no como un schema de Postgres, y
    # toda query revienta con "no such table: taller.usuarios". Mismo ajuste
    # que ya hace tests/conftest.py para SQLite en memoria, aplicado aquí
    # para que el server de dev (uvicorn contra taller.db) también funcione.
    metadata = MetaData(schema=TALLER_SCHEMA if settings.DATABASE_URL.startswith("postgresql") else None)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    NOTE: Dependencia FastAPI — inyectar con `Depends(get_db)`.
          La sesión se cierra automáticamente al finalizar el request.
    """
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
