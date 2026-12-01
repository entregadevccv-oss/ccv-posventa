"""
src/api/notas_salida.py

WHY: Endpoints REST de la Nota de Salida — entrega de repuestos a la OS
     (Fase 10.5 CTI v2, RN-SAL). Anidados bajo /ordenes, igual que
     diagnostico.py, cotizacion.py y planificacion.py.

Responsabilidad única: endpoints HTTP de la entrega. NO hace: lógica de
negocio (ver services/notas_salida.py).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.models.notas_salida import NotaSalida
from src.schemas.common import ResponseEnvelope
from src.schemas.notas_salida import EntregarItemRequest, NotaSalidaItemResponse, NotaSalidaResponse
from src.services.notas_salida import NotaSalidaService

router = APIRouter()


def _a_response(nota: NotaSalida) -> NotaSalidaResponse:
    return NotaSalidaResponse(
        id=nota.id, orden_id=nota.orden_id, numero_nota=nota.numero_nota, estado=nota.estado,
        items=[
            NotaSalidaItemResponse(
                id=i.id, producto_id=i.producto_id, producto_descripcion=i.producto.descripcion,
                cantidad_solicitada=i.cantidad_solicitada, cantidad_entregada=i.cantidad_entregada,
            )
            for i in nota.items
        ],
        created_at=nota.created_at,
    )


@router.get("/{orden_id}/notas-salida", response_model=ResponseEnvelope[NotaSalidaResponse])
async def get_nota_salida(
    orden_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[NotaSalidaResponse]:
    nota = await NotaSalidaService.get_by_orden(db, orden_id)
    if not nota:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Esta orden todavía no tiene nota de salida")
    return ResponseEnvelope(data=_a_response(nota))


@router.post(
    "/{orden_id}/notas-salida", response_model=ResponseEnvelope[NotaSalidaResponse],
    status_code=status.HTTP_201_CREATED,
)
async def generar_nota_salida(
    orden_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[NotaSalidaResponse]:
    """RN-SAL-002/004: idempotente — si ya existe, retorna la nota existente."""
    usuario_id = uuid.UUID(current_user["sub"]) if current_user.get("sub") else None
    try:
        nota = await NotaSalidaService.generar_nota_salida(db, orden_id, usuario_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=_a_response(nota))


@router.post(
    "/{orden_id}/notas-salida/items/{item_id}/entregar", response_model=ResponseEnvelope[NotaSalidaItemResponse],
)
async def entregar_item_nota_salida(
    orden_id: uuid.UUID,
    item_id: uuid.UUID,
    data: EntregarItemRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[NotaSalidaItemResponse]:
    """RN-SAL-005/007: entrega parcial — puede llamarse varias veces hasta completar la línea."""
    usuario_id = uuid.UUID(current_user["sub"]) if current_user.get("sub") else None
    try:
        item = await NotaSalidaService.entregar_item(
            db, orden_id, item_id, data.bodega_id, data.cantidad, usuario_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(
        data=NotaSalidaItemResponse(
            id=item.id, producto_id=item.producto_id, producto_descripcion=item.producto.descripcion,
            cantidad_solicitada=item.cantidad_solicitada, cantidad_entregada=item.cantidad_entregada,
        )
    )
