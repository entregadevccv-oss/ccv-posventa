"""
scripts/export_schema_docs.py

WHY: Documentación legible (Markdown) del esquema completo — tablas, columnas,
     tipos, PK/FK y comentarios — generada desde Base.metadata (misma fuente
     de verdad que export_schema_ddl.py) para no desincronizarse del código.

Responsabilidad única: generar docs/database_schema.md. NO ejecuta nada
contra una base de datos.
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import ForeignKeyConstraint

from src.core.database import Base
import src.models  # noqa: F401 — registra todos los modelos en Base.metadata

OUTPUT_PATH = Path(__file__).resolve().parent.parent / "docs" / "database_schema.md"

# WHY: agrupación por dominio de negocio — no se puede derivar de metadata
# (es una decisión de documentación), así que se mantiene a mano acá.
DOMINIOS: dict[str, list[str]] = {
    "Auth / Usuarios": ["usuarios"],
    "Clientes (Fase 1 CTI)": [
        "clientes", "tipos_persona", "tipos_identificacion",
        "tipo_identificacion_tipo_persona", "departamentos", "ciudades",
    ],
    "Vehículos (Fase 2 CTI)": [
        "vehiculos", "marcas", "lineas", "colores", "clases_vehiculo",
        "tipos_carroceria", "combustibles", "transmisiones", "vehiculo_fotos",
    ],
    "Terceros / Aseguradoras (Fase 3 CTI)": [
        "terceros", "tipos_relacion", "vehiculo_tercero_relacion",
        "aseguradoras", "peritos",
    ],
    "Citas": ["citas"],
    "Empleados": ["empleados", "seniority"],
    "Órdenes de trabajo": [
        "ordenes_trabajo", "orden_servicios", "orden_productos", "mano_obra_cotizada",
    ],
    "Recepción / Inventario del vehículo": [
        "inventario_recepcion", "inventario_zonas", "inventario_zona_fotos",
        "inventario_fotos_generales", "inventario_danos",
    ],
    "Diagnóstico / Calidad": [
        "sintomas_solicitudes", "pruebas_ruta", "control_calidad",
        "control_calidad_items", "constancia_reparacion",
    ],
    "Servicios y Paquetes": [
        "servicios", "paquetes_servicio", "paquete_componentes",
        "paquete_modelo_aplicable", "paquete_aplicado_items", "paquetes_aplicados",
        "vehiculo_modelos_paquete", "catalogo_tempario",
    ],
    "Inventario de productos (Parametrización)": [
        "productos", "marcas_producto", "lineas_producto", "tipos_producto",
        "categorias_producto", "unidades_medida", "proveedores", "catalogo_items",
    ],
    "Documentos / Configuración": [
        "documento_firmas", "configuracion_documentos", "configuracion_precios",
        "tokens_acceso_cliente",
    ],
}


def _fk_target(col_name: str, fks: list[ForeignKeyConstraint]) -> str | None:
    for fk in fks:
        if col_name in [c.parent.name for c in fk.elements]:
            elemento = next(e for e in fk.elements if e.parent.name == col_name)
            return f"→ `{elemento.column.table.name}.{elemento.column.name}` (ON DELETE {fk.ondelete or 'NO ACTION'})"
    return None


def main() -> None:
    tables_by_name = {t.name: t for t in Base.metadata.sorted_tables}
    documentadas = {t for tablas in DOMINIOS.values() for t in tablas}
    faltantes = sorted(set(tables_by_name) - documentadas)

    lines: list[str] = [
        "# Esquema de base de datos — Pit Stop IA",
        "",
        f"Generado automáticamente desde `src/models/` — {len(tables_by_name)} tablas.",
        "Para regenerar: `python -m scripts.export_schema_docs`",
        "",
        "Ver también [`database_schema.sql`](./database_schema.sql) (DDL PostgreSQL, importable en drawdb.app).",
        "",
    ]

    for dominio, nombres in DOMINIOS.items():
        lines.append(f"## {dominio}")
        lines.append("")
        for nombre in nombres:
            table = tables_by_name.get(nombre)
            if table is None:
                continue
            fks = [c for c in table.constraints if isinstance(c, ForeignKeyConstraint)]
            pk_cols = {c.name for c in table.primary_key.columns}

            lines.append(f"### `{table.name}`")
            lines.append("")
            lines.append("| Columna | Tipo | Nulo | PK | FK | Comentario |")
            lines.append("|---|---|---|---|---|---|")
            for col in table.columns:
                fk_ref = _fk_target(col.name, fks) or ""
                lines.append(
                    f"| `{col.name}` | {col.type} | {'sí' if col.nullable else 'no'} "
                    f"| {'✓' if col.name in pk_cols else ''} | {fk_ref} "
                    f"| {col.comment or ''} |"
                )
            lines.append("")

    if faltantes:
        lines.append("## Sin clasificar")
        lines.append("")
        lines.append(", ".join(f"`{n}`" for n in faltantes))
        lines.append("")

    OUTPUT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"Documentación exportada a {OUTPUT_PATH} ({len(tables_by_name)} tablas, {len(faltantes)} sin clasificar)")


if __name__ == "__main__":
    main()
