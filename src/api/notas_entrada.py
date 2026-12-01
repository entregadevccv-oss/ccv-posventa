"""
src/api/notas_entrada.py

WHY: Endpoints REST de la Nota de Entrada por Compra (Fase 10.3 CTI v2,
     RN-ENT). Mismo patrón que api/proveedores.py.

Responsabilidad única: endpoints HTTP de la compra. NO hace: lógica de
negocio (ver services/notas_entrada.py).
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.models.notas_entrada import NotaEntrada
from src.schemas.common import PaginatedResponse, PaginationMeta, PaginationParams, ResponseEnvelope
from src.schemas.notas_entrada import (
    NotaEntradaCreate,
    NotaEntradaItemResponse,
    NotaEntradaListItem,
    NotaEntradaResponse,
)
from src.services.notas_entrada import NotaEntradaService

router = APIRouter()


def _a_response(nota: NotaEntrada) -> NotaEntradaResponse:
    """WHY: nombre de proveedor/bodega y descripción de producto no son
    atributos directos de la fila — se arman aquí, mismo criterio que
    OrdenServicioItem en api/ordenes_trabajo.py."""
    return NotaEntradaResponse(
        id=nota.id,
        numero_nota=nota.numero_nota,
        tipo_compra=nota.tipo_compra,
        proveedor_id=nota.proveedor_id,
        proveedor_nombre=nota.proveedor.razon_social,
        bodega_id=nota.bodega_id,
        bodega_nombre=nota.bodega.nombre,
        orden_id=nota.orden_id,
        numero_factura=nota.numero_factura,
        observaciones=nota.observaciones,
        items=[
            NotaEntradaItemResponse(
                id=i.id, producto_id=i.producto_id, producto_descripcion=i.producto.descripcion,
                cantidad=i.cantidad, costo_unitario=i.costo_unitario,
            )
            for i in nota.items
        ],
        created_at=nota.created_at,
    )


@router.get("/", response_model=PaginatedResponse[NotaEntradaListItem])
async def list_notas_entrada(
    pagination: Annotated[PaginationParams, Depends()],
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PaginatedResponse[NotaEntradaListItem]:
    notas, total = await NotaEntradaService.list_notas_entrada(db, pagination)
    total_pages = (total + pagination.per_page - 1) // pagination.per_page
    return PaginatedResponse(
        data=[
            NotaEntradaListItem(
                id=n.id, numero_nota=n.numero_nota, tipo_compra=n.tipo_compra,
                proveedor_nombre=n.proveedor.razon_social, bodega_nombre=n.bodega.nombre,
                total_items=len(n.items),
                valor_total=sum((i.cantidad * i.costo_unitario for i in n.items), Decimal("0")),
                created_at=n.created_at,
            )
            for n in notas
        ],
        meta=PaginationMeta(page=pagination.page, per_page=pagination.per_page, total=total, total_pages=total_pages),
    )


@router.get("/{nota_id}", response_model=ResponseEnvelope[NotaEntradaResponse])
async def get_nota_entrada(
    nota_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[NotaEntradaResponse]:
    nota = await NotaEntradaService.get_by_id(db, nota_id)
    if not nota:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Nota de entrada no encontrada")
    return ResponseEnvelope(data=_a_response(nota))


@router.post("/", response_model=ResponseEnvelope[NotaEntradaResponse], status_code=status.HTTP_201_CREATED)
async def create_nota_entrada(
    data: NotaEntradaCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[NotaEntradaResponse]:
    usuario_id = uuid.UUID(current_user["sub"]) if current_user.get("sub") else None
    try:
        nota = await NotaEntradaService.crear_nota_entrada(db, data, usuario_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=_a_response(nota))
