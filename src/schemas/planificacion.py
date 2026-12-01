"""
src/schemas/planificacion.py

WHY: Schema de asignación de ejecutor por línea (Fase 9 CTI v2, RN-PLA).
     Reutiliza ManoObraCotizadaResponse / OrdenServicioItem existentes para
     la respuesta — este módulo solo define el request.

Responsabilidad única: validación de entrada de la asignación de ejecutor.
NO hace: lógica de negocio (ver services/planificacion.py).
"""

from __future__ import annotations

import uuid

from pydantic import BaseModel, Field


class AsignarEjecutorRequest(BaseModel):
    """RN-PLA-009/012/013: técnico interno o externo (ver Empleado.tipo_tecnico)."""

    ejecutor_id: uuid.UUID = Field(..., description="Técnico que ejecutará esta línea aprobada")
