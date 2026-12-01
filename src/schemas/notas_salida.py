"""
src/schemas/notas_salida.py

WHY: Schemas de la Nota de Salida — entrega de repuestos a la OS
     (Fase 10.5 CTI v2, RN-SAL).

Responsabilidad única: validación y serialización de datos de la entrega.
NO hace: lógica de negocio (ver services/notas_salida.py).
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class EntregarItemRequest(BaseModel):
    bodega_id: uuid.UUID
    cantidad: int = Field(..., gt=0, description="Cantidad a entregar en esta entrega parcial")


class NotaSalidaItemResponse(BaseModel):
    id: uuid.UUID
    producto_id: uuid.UUID
    producto_descripcion: str
    cantidad_solicitada: int
    cantidad_entregada: int

    model_config = ConfigDict(from_attributes=True)


class NotaSalidaResponse(BaseModel):
    id: uuid.UUID
    orden_id: uuid.UUID
    numero_nota: str
    estado: str
    items: list[NotaSalidaItemResponse]
    created_at: datetime
