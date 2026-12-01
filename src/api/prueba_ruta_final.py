"""
src/api/prueba_ruta_final.py

WHY: Endpoints REST de la Prueba de Ruta Final (Fase 11 CTI v2, RN-PRF).
     Anidados bajo /ordenes, igual que diagnostico.py.

Responsabilidad única: endpoints HTTP. NO hace: lógica de negocio (ver
services/prueba_ruta_final.py).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.common import ResponseEnvelope
from src.schemas.prueba_ruta_final import (
    PruebaRutaFinalFinalizar,
    PruebaRutaFinalIniciar,
    PruebaRutaFinalResponse,
)
from src.services.prueba_ruta_final import PruebaRutaFinalService

router = APIRouter()


@router.get(
    "/{orden_id}/prueba-ruta-final", response_model=ResponseEnvelope[list[PruebaRutaFinalResponse]],
)
async def listar_prueba_ruta_final(
    orden_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[list[PruebaRutaFinalResponse]]:
    pruebas = await PruebaRutaFinalService.listar(db, orden_id)
    return ResponseEnvelope(data=[PruebaRutaFinalResponse.model_validate(p) for p in pruebas])


@router.post(
    "/{orden_id}/prueba-ruta-final/iniciar", response_model=ResponseEnvelope[PruebaRutaFinalResponse],
    status_code=status.HTTP_201_CREATED,
)
async def iniciar_prueba_ruta_final(
    orden_id: uuid.UUID,
    data: PruebaRutaFinalIniciar,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[PruebaRutaFinalResponse]:
    """RN-PRF-001/003/011/013: solo con la orden 'en_reparacion' y sin una aprobada previa."""
    try:
        prueba = await PruebaRutaFinalService.iniciar(db, orden_id, data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=PruebaRutaFinalResponse.model_validate(prueba))


@router.patch(
    "/{orden_id}/prueba-ruta-final/{prueba_id}/finalizar", response_model=ResponseEnvelope[PruebaRutaFinalResponse],
)
async def finalizar_prueba_ruta_final(
    orden_id: uuid.UUID,
    prueba_id: uuid.UUID,
    data: PruebaRutaFinalFinalizar,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[PruebaRutaFinalResponse]:
    """RN-PRF-008/009/010: resultado 'aprobada' pasa la orden a 'control_calidad' automáticamente."""
    try:
        prueba = await PruebaRutaFinalService.finalizar(db, orden_id, prueba_id, data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=PruebaRutaFinalResponse.model_validate(prueba))
