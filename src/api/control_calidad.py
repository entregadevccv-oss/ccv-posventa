"""
src/api/control_calidad.py

WHY: Endpoints del Documento 6 — Control de Calidad en Reparación. Montado
     bajo /ordenes en api/router.py, mismo patrón que recepcion.py/
     diagnostico.py (sub-recurso de una orden).

Responsabilidad única: endpoints HTTP de control de calidad.
NO hace: lógica de negocio (usa services/control_calidad.py).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.common import ResponseEnvelope
from src.schemas.control_calidad import ControlCalidadCreate, ControlCalidadResponse
from src.services.control_calidad import ControlCalidadService
from src.services.recepcion import RecepcionService

router = APIRouter()


@router.post(
    "/{orden_id}/control-calidad",
    response_model=ResponseEnvelope[ControlCalidadResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Registrar (o reemplazar) el control de calidad de la orden",
)
async def registrar_control_calidad(
    orden_id: uuid.UUID,
    data: ControlCalidadCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ControlCalidadResponse]:
    """Registra el checklist de control de calidad (Documento 6) antes de pasar a 'lista_entrega'."""
    orden = await RecepcionService.get_orden_activa(db, orden_id)
    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Orden {orden_id} no encontrada"
        )

    control = await ControlCalidadService.registrar(db, orden_id, data)
    return ResponseEnvelope(data=ControlCalidadResponse.model_validate(control))


@router.get(
    "/{orden_id}/control-calidad",
    response_model=ResponseEnvelope[ControlCalidadResponse],
    summary="Consultar el control de calidad de la orden",
)
async def get_control_calidad(
    orden_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ControlCalidadResponse]:
    orden = await RecepcionService.get_orden_activa(db, orden_id)
    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Orden {orden_id} no encontrada"
        )

    control = await ControlCalidadService.get_control_calidad(db, orden_id)
    if not control:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No hay control de calidad registrado para esta orden"
        )
    return ResponseEnvelope(data=ControlCalidadResponse.model_validate(control))
