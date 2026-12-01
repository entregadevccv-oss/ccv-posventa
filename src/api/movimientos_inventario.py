"""
src/api/movimientos_inventario.py

WHY: Endpoints REST de Otros Movimientos de Entrada/Salida
     (Fase 10.4/10.6 CTI v2, RN-MEN/RN-OMS).

Responsabilidad única: endpoints HTTP de los movimientos. NO hace:
lógica de negocio (ver services/movimientos_inventario.py).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.common import ResponseEnvelope
from src.schemas.movimientos_inventario import (
    MovimientoEntradaCreate,
    MovimientoInventarioResponse,
    MovimientoSalidaCreate,
)
from src.services.movimientos_inventario import MovimientosInventarioService

router = APIRouter()


@router.post(
    "/movimientos-entrada", response_model=ResponseEnvelope[MovimientoInventarioResponse],
    status_code=status.HTTP_201_CREATED,
)
async def registrar_movimiento_entrada(
    data: MovimientoEntradaCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[MovimientoInventarioResponse]:
    usuario_id = uuid.UUID(current_user["sub"]) if current_user.get("sub") else None
    try:
        movimiento = await MovimientosInventarioService.registrar_entrada(db, data, usuario_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=MovimientoInventarioResponse.model_validate(movimiento))


@router.post(
    "/movimientos-salida", response_model=ResponseEnvelope[MovimientoInventarioResponse],
    status_code=status.HTTP_201_CREATED,
)
async def registrar_movimiento_salida(
    data: MovimientoSalidaCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[MovimientoInventarioResponse]:
    usuario_id = uuid.UUID(current_user["sub"]) if current_user.get("sub") else None
    try:
        movimiento = await MovimientosInventarioService.registrar_salida(db, data, usuario_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=MovimientoInventarioResponse.model_validate(movimiento))
