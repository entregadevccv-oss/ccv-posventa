"""
src/schemas/notas_entrada.py

WHY: Schemas de la Nota de Entrada por Compra (Fase 10.3 CTI v2, RN-ENT).

Responsabilidad única: validación y serialización de datos de la compra.
NO hace: lógica de negocio (ver services/notas_entrada.py).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class NotaEntradaItemCreate(BaseModel):
    producto_id: uuid.UUID
    cantidad: int = Field(..., gt=0)
    costo_unitario: Decimal = Field(..., gt=0)


class NotaEntradaCreate(BaseModel):
    tipo_compra: Literal["nacional", "importacion"]
    proveedor_id: uuid.UUID
    bodega_id: uuid.UUID
    orden_id: uuid.UUID | None = Field(None, description="Compra por demanda asociada a una OS (opcional)")
    numero_factura: str | None = Field(None, max_length=50)
    observaciones: str | None = None
    items: list[NotaEntradaItemCreate] = Field(..., min_length=1)


class NotaEntradaItemResponse(BaseModel):
    id: uuid.UUID
    producto_id: uuid.UUID
    producto_descripcion: str
    cantidad: int
    costo_unitario: Decimal

    model_config = ConfigDict(from_attributes=True)


class NotaEntradaResponse(BaseModel):
    id: uuid.UUID
    numero_nota: str
    tipo_compra: str
    proveedor_id: uuid.UUID
    proveedor_nombre: str
    bodega_id: uuid.UUID
    bodega_nombre: str
    orden_id: uuid.UUID | None
    numero_factura: str | None
    observaciones: str | None
    items: list[NotaEntradaItemResponse]
    created_at: datetime


class NotaEntradaListItem(BaseModel):
    id: uuid.UUID
    numero_nota: str
    tipo_compra: str
    proveedor_nombre: str
    bodega_nombre: str
    total_items: int
    valor_total: Decimal
    created_at: datetime
