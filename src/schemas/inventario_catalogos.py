"""
src/schemas/inventario_catalogos.py

WHY: Schemas Pydantic de los maestros de inventario (Marca, Línea, Tipo,
     Categoría, Unidad de Medida) — administrados desde Parametrización.
     Las 5 tablas comparten la misma forma (nombre + activo), un solo set
     de schemas sirve para las 5 (el modelo se pasa por separado en cada
     endpoint, ver api/inventario_catalogos.py).

Responsabilidad única: validación y serialización de los maestros de
inventario. NO hace: lógica de negocio, CRUD de Producto.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CatalogoInventarioCreate(BaseModel):
    nombre: str = Field(..., min_length=1, max_length=100)


class CatalogoInventarioUpdate(BaseModel):
    nombre: str | None = Field(None, min_length=1, max_length=100)
    activo: bool | None = None


class CatalogoInventarioResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nombre: str
    activo: bool
    created_at: datetime


class FilaOmitidaCsv(BaseModel):
    """WHY: reporta por qué una fila del CSV no se creó — RN acordada con el
    usuario (ago 2026): al importar, un nombre duplicado se omite y se
    reporta, nunca se crea un duplicado ni se pisa el existente."""

    fila: int = Field(..., description="Número de fila del CSV (1 = encabezado)")
    nombre: str | None = None
    motivo: str


class ImportarCsvResultado(BaseModel):
    creados: int
    omitidos: list[FilaOmitidaCsv]
