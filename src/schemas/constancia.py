"""
src/schemas/constancia.py

WHY: Schemas Pydantic del Documento 4 — Constancia de Reparación.

Responsabilidad única: validación y serialización de la constancia de
entrega. NO hace: lógica de negocio (ver services/constancia.py).
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ConstanciaReparacionCreate(BaseModel):
    """Schema para registrar/reemplazar la constancia de entrega de una orden."""

    persona_autorizada_retiro: str | None = Field(
        None, max_length=150, description="Solo si retira el vehículo alguien distinto al cliente titular"
    )
    direccion_autorizada_retiro: str | None = Field(None, max_length=200)
    telefono_autorizada_retiro: str | None = Field(None, max_length=30)
    inspeccion_5000: bool | None = None
    inspeccion_10000: bool | None = None
    inspeccion_15000: bool | None = None
    entrega_repuestos: bool | None = None


class ConstanciaReparacionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    orden_id: uuid.UUID
    persona_autorizada_retiro: str | None
    direccion_autorizada_retiro: str | None
    telefono_autorizada_retiro: str | None
    inspeccion_5000: bool | None
    inspeccion_10000: bool | None
    inspeccion_15000: bool | None
    entrega_repuestos: bool | None
    created_at: datetime
