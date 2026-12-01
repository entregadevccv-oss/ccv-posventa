"""
src/api/bodegas.py

WHY: Endpoints REST del catálogo de bodegas y su saldo de stock
     (Fase 10 CTI v2, RN-BOD). Mismo patrón que api/proveedores.py.

Responsabilidad única: endpoints HTTP de bodegas. NO hace: lógica de
negocio (ver services/bodegas.py, services/inventario_bodegas.py).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.bodegas import (
    BodegaCreate,
    BodegaListItem,
    BodegaResponse,
    BodegaUpdate,
    ProductoBodegaStockItem,
)
from src.schemas.common import PaginatedResponse, PaginationMeta, PaginationParams, ResponseEnvelope
from src.services.bodegas import BodegaService
from src.services.inventario_bodegas import StockBodegaService

router = APIRouter()


@router.get("/", response_model=PaginatedResponse[BodegaListItem])
async def list_bodegas(
    pagination: Annotated[PaginationParams, Depends()],
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PaginatedResponse[BodegaListItem]:
    bodegas, total = await BodegaService.list_bodegas(db, pagination)
    total_pages = (total + pagination.per_page - 1) // pagination.per_page
    return PaginatedResponse(
        data=[BodegaListItem.model_validate(b) for b in bodegas],
        meta=PaginationMeta(page=pagination.page, per_page=pagination.per_page, total=total, total_pages=total_pages),
    )


@router.get("/{bodega_id}", response_model=ResponseEnvelope[BodegaResponse])
async def get_bodega(
    bodega_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[BodegaResponse]:
    bodega = await BodegaService.get_by_id(db, bodega_id)
    if not bodega:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bodega no encontrada")
    return ResponseEnvelope(data=BodegaResponse.model_validate(bodega))


@router.get("/{bodega_id}/stock", response_model=ResponseEnvelope[list[ProductoBodegaStockItem]])
async def get_stock_bodega(
    bodega_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[list[ProductoBodegaStockItem]]:
    """WHY: saldo por producto en esta bodega — solo productos con existencias (stock_actual > 0)."""
    bodega = await BodegaService.get_by_id(db, bodega_id)
    if not bodega:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bodega no encontrada")

    filas = await StockBodegaService.listar_por_bodega(db, bodega_id)
    return ResponseEnvelope(
        data=[
            ProductoBodegaStockItem(
                producto_id=f.producto_id,
                producto_descripcion=f.producto.descripcion,
                stock_actual=f.stock_actual,
                costo_promedio=f.costo_promedio,
            )
            for f in filas
        ]
    )


@router.post("/", response_model=ResponseEnvelope[BodegaResponse], status_code=status.HTTP_201_CREATED)
async def create_bodega(
    data: BodegaCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[BodegaResponse]:
    try:
        bodega = await BodegaService.create_bodega(db, data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=BodegaResponse.model_validate(bodega))


@router.put("/{bodega_id}", response_model=ResponseEnvelope[BodegaResponse])
async def update_bodega(
    bodega_id: uuid.UUID,
    data: BodegaUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[BodegaResponse]:
    try:
        bodega = await BodegaService.update_bodega(db, bodega_id, data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    if not bodega:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bodega no encontrada")
    return ResponseEnvelope(data=BodegaResponse.model_validate(bodega))


@router.delete("/{bodega_id}", response_model=ResponseEnvelope[dict])
async def delete_bodega(
    bodega_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[dict]:
    if not current_user.get("is_admin", False):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Solo administradores pueden eliminar bodegas")
    try:
        success = await BodegaService.delete_bodega(db, bodega_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bodega no encontrada")
    return ResponseEnvelope(data={"message": "Bodega eliminada exitosamente"})


@router.post("/{bodega_id}/reactivate", response_model=ResponseEnvelope[dict])
async def reactivate_bodega(
    bodega_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[dict]:
    if not current_user.get("is_admin", False):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Solo administradores pueden reactivar bodegas")
    success = await BodegaService.reactivate_bodega(db, bodega_id)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bodega no está eliminada o no existe")
    return ResponseEnvelope(data={"message": "Bodega reactivada exitosamente"})
