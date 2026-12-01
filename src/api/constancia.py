"""
src/api/constancia.py

WHY: Endpoints del Documento 4 — Constancia de Reparación. Montado bajo
     /ordenes en api/router.py, mismo patrón que recepcion.py/
     control_calidad.py (sub-recurso de una orden).

Responsabilidad única: endpoints HTTP de la constancia de entrega.
NO hace: lógica de negocio (usa services/constancia.py).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.common import ResponseEnvelope
from src.schemas.constancia import ConstanciaReparacionCreate, ConstanciaReparacionResponse
from src.services.constancia import ConstanciaService
from src.services.recepcion import RecepcionService

router = APIRouter()


@router.post(
    "/{orden_id}/constancia-reparacion",
    response_model=ResponseEnvelope[ConstanciaReparacionResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Registrar (o reemplazar) la constancia de reparación de la orden",
)
async def registrar_constancia(
    orden_id: uuid.UUID,
    data: ConstanciaReparacionCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ConstanciaReparacionResponse]:
    """Registra la constancia de entrega (Documento 4) — autorización a tercero e inspecciones periódicas."""
    orden = await RecepcionService.get_orden_activa(db, orden_id)
    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Orden {orden_id} no encontrada"
        )

    constancia = await ConstanciaService.registrar(db, orden_id, data)
    return ResponseEnvelope(data=ConstanciaReparacionResponse.model_validate(constancia))


@router.get(
    "/{orden_id}/constancia-reparacion",
    response_model=ResponseEnvelope[ConstanciaReparacionResponse],
    summary="Consultar la constancia de reparación de la orden",
)
async def get_constancia(
    orden_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ConstanciaReparacionResponse]:
    orden = await RecepcionService.get_orden_activa(db, orden_id)
    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Orden {orden_id} no encontrada"
        )

    constancia = await ConstanciaService.get_constancia(db, orden_id)
    if not constancia:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No hay constancia de reparación registrada para esta orden"
        )
    return ResponseEnvelope(data=ConstanciaReparacionResponse.model_validate(constancia))
