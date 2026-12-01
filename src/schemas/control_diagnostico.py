"""
src/schemas/control_diagnostico.py

WHY: Schemas del Control del Diagnóstico — SLA (Fase 5.4 CTI v2,
     RN-CDG). vencido/minutos_restantes/fecha_limite/prorrogas_disponibles
     son calculados (ver services/control_diagnostico.py), no columnas.

Responsabilidad única: validación de entrada/salida. NO hace: lógica de
negocio (ver services/control_diagnostico.py).
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ConfirmarDiagnosticoRequest(BaseModel):
    """RN-CDG-009: solo el Jefe de Taller puede confirmar la finalización."""

    jefe_taller_id: uuid.UUID = Field(..., description="Jefe de taller que confirma")


class AutorizarProrrogaRequest(BaseModel):
    """RN-CDG-004/005: máximo 2 prórrogas de 15 minutos, autorizadas por el Jefe de Taller."""

    jefe_taller_id: uuid.UUID = Field(..., description="Jefe de taller que autoriza la prórroga")


class ReasignarTecnicoRequest(BaseModel):
    """RN-CDG-014/015: reasignar técnico mientras el diagnóstico está en curso (no confirmado)."""

    tecnico_id: uuid.UUID
    motivo: str | None = None


class ProrrogaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    numero: int
    duracion_minutos: int
    autorizada_por_id: uuid.UUID
    created_at: datetime


class ControlDiagnosticoResponse(BaseModel):
    id: uuid.UUID
    orden_id: uuid.UUID
    fecha_inicio: datetime
    fecha_limite: datetime
    prorrogas_autorizadas: int
    prorrogas_disponibles: int
    vencido: bool
    minutos_restantes: int | None
    confirmado: bool
    fecha_confirmacion: datetime | None
    confirmado_por_id: uuid.UUID | None
    prorrogas: list[ProrrogaResponse]


class ReasignacionTecnicoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    orden_id: uuid.UUID
    tecnico_anterior_id: uuid.UUID | None
    tecnico_nuevo_id: uuid.UUID
    motivo: str | None
    created_at: datetime
