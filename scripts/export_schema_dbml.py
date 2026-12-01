"""
scripts/export_schema_dbml.py

WHY: DBML (dbml.dbdiagram.io) es el formato de importación más portable y
     mejor soportado por drawdb.app — respaldo del DDL de PostgreSQL
     (export_schema_ddl.py) por si el parser SQL de drawdb no reconoce algún
     tipo/cláusula específico de Postgres (UUID, gen_random_uuid(), etc.).

Responsabilidad única: generar docs/database_schema.dbml desde Base.metadata.
NO ejecuta nada contra una base de datos.
"""

from __future__ import annotations

import re
from pathlib import Path

from sqlalchemy import ForeignKeyConstraint

from src.core.database import Base
import src.models  # noqa: F401 — registra todos los modelos en Base.metadata

OUTPUT_PATH = Path(__file__).resolve().parent.parent / "docs" / "database_schema.dbml"

# WHY: DBML no tiene UUID nativo — se mapea a `uuid` (tipo custom, drawdb/
# dbdiagram lo aceptan como texto de tipo libre).
_TYPE_OVERRIDES = {
    "UUID": "uuid",
}


def _dbml_type(col) -> str:
    type_name = str(col.type).split("(")[0].strip()
    return _TYPE_OVERRIDES.get(type_name, str(col.type)).lower()


def _escape_note(text: str) -> str:
    return text.replace("'", "\\'").replace("\n", " ")


_IDENTIFIER_SIMPLE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")


def _dbml_identifier(name: str) -> str:
    """WHY: DBML solo garantiza parseo de identificadores ASCII sin comillas
    — columnas con tildes/ñ (ej. `año`) se citan entre comillas dobles, mismo
    criterio defensivo que ya aplica SQLAlchemy en el DDL de Postgres."""
    return name if _IDENTIFIER_SIMPLE.match(name) else f'"{name}"'


def main() -> None:
    tables = Base.metadata.sorted_tables
    lines: list[str] = [
        "// Pit Stop IA — esquema completo de base de datos (DBML)",
        "// Generado automáticamente desde src/models/ (SQLAlchemy metadata)",
        f"// Tablas: {len(tables)}",
        "// Para regenerar: python -m scripts.export_schema_dbml",
        "// Importar en https://drawdb.app (File -> Import -> DBML)",
        "",
    ]

    refs: list[str] = []

    for table in tables:
        pk_cols = {c.name for c in table.primary_key.columns}
        fks = [c for c in table.constraints if isinstance(c, ForeignKeyConstraint)]

        lines.append(f"Table {table.name} {{")
        for col in table.columns:
            flags = []
            if col.name in pk_cols:
                flags.append("pk")
            if not col.nullable and col.name not in pk_cols:
                flags.append("not null")
            if col.unique:
                flags.append("unique")
            if col.comment:
                flags.append(f"note: '{_escape_note(col.comment)}'")

            flag_str = f" [{', '.join(flags)}]" if flags else ""
            lines.append(f"  {_dbml_identifier(col.name)} {_dbml_type(col)}{flag_str}")

            for fk in fks:
                for element in fk.elements:
                    if element.parent.name == col.name:
                        # WHY: DBML usa las palabras tal cual ("set null", no
                        # "set-null") — ver spec de Ref actions.
                        delete_rule = (fk.ondelete or "no action").lower()
                        refs.append(
                            f"Ref: {table.name}.{_dbml_identifier(col.name)} > "
                            f"{element.column.table.name}.{_dbml_identifier(element.column.name)} "
                            f"[delete: {delete_rule}]"
                        )
        lines.append("}")
        lines.append("")

    lines.append("// ── Relaciones ───────────────────────────────────────────────────────")
    lines.append("")
    lines.extend(refs)

    OUTPUT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"DBML exportado a {OUTPUT_PATH} ({len(tables)} tablas, {len(refs)} relaciones)")


if __name__ == "__main__":
    main()
