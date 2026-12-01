"""
alembic/env.py

WHY: Entry point de Alembic para migraciones. Lee DATABASE_URL del .env
      y configura el metadata de modelos automáticamente.
"""

from __future__ import annotations

import os
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool
from sqlalchemy import text as sa_text

# Agregar src/ al path para importar modelos
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.config import get_settings
from src.core.database import TALLER_SCHEMA
from src.models import Base

settings = get_settings()

config = context.config
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL_SYNC)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

# WHY (ecosistema CCV): Postgres compartido con un schema por módulo — el
# historial de Alembic de este módulo (alembic_version) vive DENTRO de
# "taller", no en public, para no colisionar con el historial de otros
# módulos (ventas, etc.) que comparten la misma base de datos física. Ver
# src/core/database.py::TALLER_SCHEMA.
#
# include_schemas=True + include_name limita el autogenerate a las tablas de
# ESTE módulo — sin esto, Alembic reflejaría también las tablas de otros
# schemas (ventas, marketing, ...) presentes en la misma base de datos y
# podría proponer "corregirlas" o borrarlas por no estar en este metadata.
def _include_name(name: str, type_: str, parent_names: dict) -> bool:
    if type_ == "schema":
        return name in (TALLER_SCHEMA, None)
    return True


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    # WHY: el modo offline (`alembic upgrade head --sql`, genera SQL sin
    # conectar) asume el motor real de destino por la URL — SQLite dev no usa
    # este modo en la práctica, así que aquí sí se asume Postgres siempre.
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        version_table_schema=TALLER_SCHEMA,
        include_schemas=True,
        include_name=_include_name,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        # WHY: SQLite (dev local, taller.db) no soporta schemas al estilo
        # Postgres sin ATTACH DATABASE manual — los parámetros de schema solo
        # se aplican contra Postgres (ccv_ecosystem_db compartido). Contra
        # SQLite, Alembic corre exactamente como antes de este cambio
        # (alembic_version sin calificar, sin include_schemas) — las 31
        # migraciones existentes no tienen prefijo de schema hardcodeado, así
        # que replican igual. `alembic revision --autogenerate` sí requiere
        # Postgres para dar resultados correctos a partir de ahora (Base.metadata
        # ya espera schema="taller" — ver src/core/database.py).
        schema_kwargs: dict[str, object] = {}
        if connection.dialect.name == "postgresql":
            # WHY: auto-provisiona el schema si no existe todavía — evita un
            # paso manual de DBA olvidable antes del primer
            # `alembic upgrade head` contra una base de datos nueva (ver
            # DEPLOY.md). Es un no-op si ya existe.
            connection.execute(sa_text(f"CREATE SCHEMA IF NOT EXISTS {TALLER_SCHEMA}"))
            # WHY: crear el schema no basta — las 31 migraciones existentes
            # usan op.create_table SIN calificar (igual que el resto del
            # repo), así que aterrizan en el primer schema del search_path
            # de ESTA conexión. Sin esto, replicarían en "public" en vez de
            # "taller" contra una base de datos nueva.
            connection.execute(sa_text(f"SET search_path TO {TALLER_SCHEMA}, public"))
            schema_kwargs = {
                "version_table_schema": TALLER_SCHEMA,
                "include_schemas": True,
                "include_name": _include_name,
            }
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            **schema_kwargs,
        )
        with context.begin_transaction():
            context.run_migrations()
        # WHY: el CREATE SCHEMA/SET search_path de arriba usan connection.execute()
        # antes de context.begin_transaction() — eso abre una transacción implícita
        # en `connection` que Alembic detecta como "externa" (no propia) al recibir
        # `connection=` ya conectada, así que begin_transaction() NO hace commit al
        # salir del `with` (asume que el dueño de la transacción es quien la abrió).
        # Sin este commit explícito, connectable.connect() hace ROLLBACK silencioso
        # al cerrar la conexión y ninguna migración queda escrita — se detectó
        # corriendo `alembic upgrade head` por primera vez contra Postgres real.
        connection.commit()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
