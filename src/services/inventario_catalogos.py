"""
src/services/inventario_catalogos.py

WHY: Las 5 tablas de maestros de inventario (Marca, Línea, Tipo, Categoría,
     Unidad de Medida — ver src/models/inventario_catalogos.py) comparten
     exactamente la misma forma y lógica de negocio (crear con unicidad
     case-insensitive, listar, renombrar, activar/desactivar) — un solo
     servicio parametrizado por la clase de modelo evita 5 clases casi
     idénticas.

Responsabilidad única: CRUD de los maestros de inventario. NO hace: CRUD de
Producto en sí (ver services/productos.py), definición de endpoints.
"""

from __future__ import annotations

import csv
import io
import uuid
from collections.abc import Sequence
from typing import Any, TypeVar

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import Base

ModeloCatalogo = TypeVar("ModeloCatalogo", bound=Base)

# WHY: delimitador ';' (no ',') — Excel en configuración regional es-CO usa
# coma como separador decimal, así que el CSV que abre por doble clic sin
# desconfigurar Excel es el delimitado por punto y coma.
CSV_DELIMITADOR = ";"
CSV_VALORES_INACTIVO = {"no", "false", "0", "inactivo"}


class CatalogoInventarioService:
    """WHY: genérico sobre el modelo — cada endpoint le pasa su propia clase
    (MarcaProducto, LineaProducto, etc.), la lógica no se repite 5 veces."""

    @staticmethod
    async def listar(
        db: AsyncSession, model: type[ModeloCatalogo], solo_activos: bool = True
    ) -> list[ModeloCatalogo]:
        query = select(model).order_by(model.nombre)
        if solo_activos:
            query = query.where(model.activo.is_(True))
        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def get_by_id(
        db: AsyncSession, model: type[ModeloCatalogo], item_id: uuid.UUID
    ) -> ModeloCatalogo | None:
        result = await db.execute(select(model).where(model.id == item_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def crear(
        db: AsyncSession, model: type[ModeloCatalogo], nombre: str
    ) -> ModeloCatalogo:
        """WHY: unicidad case-insensitive — 'Aceite' y 'aceite' son el mismo
        maestro, mismo criterio que Marca/Linea/Color en catalogos.py."""
        existente = await db.execute(
            select(model).where(func.lower(model.nombre) == nombre.strip().lower())
        )
        if existente.scalar_one_or_none():
            raise ValueError(f"'{nombre}' ya existe en este catálogo")

        item = model(nombre=nombre.strip())
        db.add(item)
        await db.flush()
        await db.refresh(item)
        return item

    @staticmethod
    async def actualizar(
        db: AsyncSession,
        model: type[ModeloCatalogo],
        item_id: uuid.UUID,
        nombre: str | None = None,
        activo: bool | None = None,
    ) -> ModeloCatalogo | None:
        item = await CatalogoInventarioService.get_by_id(db, model, item_id)
        if not item:
            return None

        if nombre is not None and nombre.strip().lower() != item.nombre.lower():
            existente = await db.execute(
                select(model).where(
                    func.lower(model.nombre) == nombre.strip().lower(), model.id != item_id
                )
            )
            if existente.scalar_one_or_none():
                raise ValueError(f"'{nombre}' ya existe en este catálogo")
            item.nombre = nombre.strip()

        if activo is not None:
            item.activo = activo

        await db.flush()
        await db.refresh(item)
        return item

    @staticmethod
    def exportar_csv(items: Sequence[ModeloCatalogo]) -> str:
        """WHY: exporta TODO (incluye inactivos) — sirve como plantilla de
        importación y como respaldo/edición masiva en Excel, no solo lectura
        de lo que hoy está activo en los desplegables."""
        buffer = io.StringIO()
        escritor = csv.writer(buffer, delimiter=CSV_DELIMITADOR)
        escritor.writerow(["nombre", "activo"])
        for item in items:
            escritor.writerow([item.nombre, "si" if item.activo else "no"])
        return buffer.getvalue()

    @staticmethod
    def parsear_csv(texto: str) -> list[dict[str, Any]]:
        """
        WHY: separado de importar_csv() para que el parseo (encabezados,
        columna 'activo' opcional) sea testeable sin tocar la base de datos.

        Lanza ValueError si falta la columna 'nombre' — mismo criterio que
        crear()/actualizar(), que ya usan ValueError para errores de
        entrada que el endpoint traduce a HTTP 400.
        """
        lector = csv.DictReader(io.StringIO(texto), delimiter=CSV_DELIMITADOR)
        if not lector.fieldnames or "nombre" not in [(c or "").strip().lower() for c in lector.fieldnames]:
            raise ValueError("El CSV debe tener una columna 'nombre' (usa la plantilla de exportar-csv)")

        # WHY: normaliza encabezados a minúscula — un usuario editando en
        # Excel puede capitalizar "Nombre"/"Activo" sin darse cuenta.
        campos = {(c or "").strip().lower(): c for c in lector.fieldnames}
        activo_col = campos.get("activo")

        filas = []
        for fila in lector:
            nombre = (fila.get(campos["nombre"]) or "").strip()
            activo_raw = (fila.get(activo_col) or "").strip().lower() if activo_col else ""
            filas.append({"nombre": nombre, "activo": activo_raw not in CSV_VALORES_INACTIVO})
        return filas

    @staticmethod
    async def importar_csv(
        db: AsyncSession, model: type[ModeloCatalogo], texto: str
    ) -> tuple[int, list[dict[str, Any]]]:
        """
        WHY: carga masiva pedida por el usuario (ago 2026) — un nombre que ya
        existe en el catálogo (comparación case-insensitive, mismo criterio
        que crear()) se omite y se reporta; nunca crea un duplicado ni
        sobrescribe el existente.
        """
        filas = CatalogoInventarioService.parsear_csv(texto)

        creados = 0
        omitidos: list[dict[str, Any]] = []
        for numero_fila, fila in enumerate(filas, start=2):  # fila 1 = encabezado
            nombre = fila["nombre"]
            if not nombre:
                omitidos.append({"fila": numero_fila, "nombre": None, "motivo": "nombre vacío"})
                continue
            try:
                item = await CatalogoInventarioService.crear(db, model, nombre)
            except ValueError:
                omitidos.append(
                    {"fila": numero_fila, "nombre": nombre, "motivo": "ya existe en este catálogo"}
                )
                continue

            if not fila["activo"]:
                item.activo = False
            creados += 1

        await db.flush()
        return creados, omitidos
