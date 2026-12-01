"""
scripts/export_schema_ddl.py

WHY: Exportar el esquema completo (tablas, columnas, tipos, PK/FK, comentarios)
     a un archivo .sql compilado para PostgreSQL, para documentación y para
     importar en herramientas de diagramación como drawdb.app.

Responsabilidad única: generar el DDL a partir de Base.metadata (fuente de
verdad real de SQLAlchemy). NO ejecuta nada contra una base de datos.
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from src.core.database import Base
import src.models  # noqa: F401 — registra todos los modelos en Base.metadata

OUTPUT_PATH = Path(__file__).resolve().parent.parent / "docs" / "database_schema.sql"

dialect = postgresql.dialect()


def main() -> None:
    tables = Base.metadata.sorted_tables
    lines: list[str] = [
        "-- Pit Stop IA — esquema completo de base de datos",
        "-- Generado automáticamente desde src/models/ (SQLAlchemy metadata)",
        "-- Dialecto: PostgreSQL (motor de producción)",
        f"-- Tablas: {len(tables)}",
        "--",
        "-- Para regenerar: python scripts/export_schema_ddl.py",
        "",
    ]

    # WHY: sorted_tables ya ordena por dependencia (padres antes que hijos),
    # así que las FK quedan declaradas inline en cada CREATE TABLE — sin
    # necesidad de un bloque ALTER TABLE separado (que las duplicaría).
    for table in tables:
        create_sql = str(CreateTable(table).compile(dialect=dialect)).strip()
        lines.append(f"-- Tabla: {table.name}")
        if table.comment:
            lines.append(f"-- {table.comment}")
        lines.append(create_sql + ";")
        lines.append("")

        for column in table.columns:
            if column.comment:
                lines.append(
                    f"COMMENT ON COLUMN {table.name}.{column.name} IS "
                    f"'{column.comment.replace(chr(39), chr(39) * 2)}';"
                )
        lines.append("")

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"Esquema exportado a {OUTPUT_PATH} ({len(tables)} tablas)")


if __name__ == "__main__":
    main()
