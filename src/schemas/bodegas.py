"""
src/schemas/bodegas.py

WHY: Schemas de Pydantic para el catálogo de bodegas y su saldo de stock
     por producto (Fase 10 CTI v2).

Responsabilidad única: validación y serialización de datos de bodegas.
NO hace: lógica de negocio, operaciones de base de datos.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.core.dian import validar_direccion_dian


def _validar_direccion_dian_opcional(v: str | None) -> str | None:
    """WHY: direccion es opcional en Bodega (a diferencia de Cliente, donde
    es obligatoria) — solo se valida el formato si viene un valor,
    reutilizando el mismo validador DIAN de src/core/dian.py."""
    if v is None or v == "":
        return v
    if not validar_direccion_dian(v):
        raise ValueError(
            "La dirección debe seguir la nomenclatura urbana nacional, ej: CL 26 # 68-35"
        )
    return v


class BodegaBase(BaseModel):
    """Campos base de la bodega."""

    codigo_bodega: str = Field(..., min_length=1, max_length=20, description="Código único de la bodega")
    nombre: str = Field(..., min_length=2, max_length=100, description="Nombre único de la bodega")
    direccion: str | None = Field(None, description="Dirección física de la bodega")
    responsable: str | None = Field(None, max_length=255, description="Persona responsable de la bodega")

    @field_validator("codigo_bodega", mode="before")
    @classmethod
    def validar_codigo_bodega(cls, v: str) -> str:
        """WHY: mismo criterio que Proveedor.codigo_proveedor — normalizar para evitar duplicados por mayúsculas/espacios."""
        if isinstance(v, str):
            return v.strip().upper()
        return v

    @field_validator("direccion")
    @classmethod
    def validate_direccion(cls, v: str | None) -> str | None:
        return _validar_direccion_dian_opcional(v)


class BodegaCreate(BodegaBase):
    """Schema para crear bodega."""
    pass


class BodegaUpdate(BaseModel):
    """Schema para actualizar bodega (todos los campos opcionales)."""

    nombre: str | None = Field(None, min_length=2, max_length=100)
    direccion: str | None = None
    responsable: str | None = Field(None, max_length=255)

    @field_validator("direccion")
    @classmethod
    def validate_direccion(cls, v: str | None) -> str | None:
        return _validar_direccion_dian_opcional(v)


class BodegaResponse(BodegaBase):
    """Schema de respuesta con datos completos de la bodega."""

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BodegaListItem(BaseModel):
    """Schema para listado de bodegas (campos resumidos)."""

    id: uuid.UUID
    codigo_bodega: str
    nombre: str
    responsable: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProductoBodegaStockItem(BaseModel):
    """WHY: fila de saldo por producto dentro de una bodega — usada en GET /bodegas/{id}/stock."""

    producto_id: uuid.UUID
    producto_descripcion: str
    stock_actual: int
    costo_promedio: Decimal | None

    model_config = ConfigDict(from_attributes=True)
