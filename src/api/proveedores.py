"""
src/api/proveedores.py

WHY: Endpoints REST para gestión de proveedores del taller.
     CRUD completo con búsqueda y paginación.

Responsabilidad única: endpoints HTTP de proveedores.
NO hace: lógica de negocio (usa services/), validaciones (usa schemas/).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.common import PaginatedResponse, PaginationMeta, PaginationParams, ResponseEnvelope
from src.schemas.proveedores import (
    ProveedorCreate,
    ProveedorListItem,
    ProveedorResponse,
    ProveedorUpdate,
)
from src.services.proveedores import ProveedorService

router = APIRouter()


@router.get("/", response_model=PaginatedResponse[ProveedorListItem])
async def list_proveedores(
    pagination: Annotated[PaginationParams, Depends()],
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    tipo_proveedor: Annotated[str | None, Query(description="Filtrar por tipo de proveedor")] = None
) -> PaginatedResponse[ProveedorListItem]:
    """
    WHY: Listar proveedores con paginación y filtro opcional por tipo.
         Lista resumida para performance en UI.
    """
    proveedores, total = await ProveedorService.list_proveedores(db, pagination, tipo_proveedor)

    proveedor_items = [
        ProveedorListItem(
            id=str(p.id),
            codigo_proveedor=p.codigo_proveedor,
            razon_social=p.razon_social,
            tipo_proveedor=p.tipo_proveedor,
            telefono=p.telefono,
            email=p.email,
            calificacion=p.calificacion,
            created_at=p.created_at
        )
        for p in proveedores
    ]

    total_pages = (total + pagination.per_page - 1) // pagination.per_page
    meta = PaginationMeta(
        page=pagination.page,
        per_page=pagination.per_page,
        total=total,
        total_pages=total_pages
    )

    return PaginatedResponse(data=proveedor_items, meta=meta)


@router.get("/search", response_model=PaginatedResponse[ProveedorListItem])
async def search_proveedores(
    q: Annotated[str, Query(min_length=2, description="Término de búsqueda")],
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    campo: Annotated[str, Query(description="Campo a buscar")] = "razon_social",
    pagination: Annotated[PaginationParams, Depends()] = PaginationParams()
) -> PaginatedResponse[ProveedorListItem]:
    """
    WHY: Buscar proveedores por diferentes campos.
         Esencial para encontrar proveedores rápidamente.
    """
    campos_permitidos = {"razon_social", "codigo_proveedor", "tipo_proveedor", "email", "all"}
    if campo not in campos_permitidos:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Campo debe ser uno de: {', '.join(campos_permitidos)}"
        )

    proveedores, total = await ProveedorService.search_proveedores(db, q, campo, pagination)

    proveedor_items = [
        ProveedorListItem(
            id=str(p.id),
            codigo_proveedor=p.codigo_proveedor,
            razon_social=p.razon_social,
            tipo_proveedor=p.tipo_proveedor,
            telefono=p.telefono,
            email=p.email,
            calificacion=p.calificacion,
            created_at=p.created_at
        )
        for p in proveedores
    ]

    total_pages = (total + pagination.per_page - 1) // pagination.per_page
    meta = PaginationMeta(
        page=pagination.page,
        per_page=pagination.per_page,
        total=total,
        total_pages=total_pages
    )

    return PaginatedResponse(data=proveedor_items, meta=meta)


@router.get("/{proveedor_id}", response_model=ResponseEnvelope[ProveedorResponse])
async def get_proveedor(
    proveedor_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[ProveedorResponse]:
    """Obtener proveedor por ID."""
    proveedor = await ProveedorService.get_by_id(db, proveedor_id)
    if not proveedor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Proveedor no encontrado"
        )

    proveedor_response = ProveedorResponse(
        id=str(proveedor.id),
        codigo_proveedor=proveedor.codigo_proveedor,
        identificacion_tributaria=proveedor.identificacion_tributaria,
        documento_identidad=proveedor.documento_identidad,
        razon_social=proveedor.razon_social,
        direccion=proveedor.direccion,
        ubicacion=proveedor.ubicacion,
        telefono=proveedor.telefono,
        fax=proveedor.fax,
        contacto=proveedor.contacto,
        tipo_proveedor=proveedor.tipo_proveedor,
        email=proveedor.email,
        sitio_web=proveedor.sitio_web,
        condiciones_pago=proveedor.condiciones_pago,
        calificacion=proveedor.calificacion,
        notas=proveedor.notas,
        created_at=proveedor.created_at,
        updated_at=proveedor.updated_at
    )

    return ResponseEnvelope(data=proveedor_response)


@router.post("/", response_model=ResponseEnvelope[ProveedorResponse], status_code=status.HTTP_201_CREATED)
async def create_proveedor(
    proveedor_data: ProveedorCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[ProveedorResponse]:
    """Crear nuevo proveedor."""
    try:
        proveedor = await ProveedorService.create_proveedor(db, proveedor_data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

    proveedor_response = ProveedorResponse(
        id=str(proveedor.id),
        codigo_proveedor=proveedor.codigo_proveedor,
        identificacion_tributaria=proveedor.identificacion_tributaria,
        documento_identidad=proveedor.documento_identidad,
        razon_social=proveedor.razon_social,
        direccion=proveedor.direccion,
        ubicacion=proveedor.ubicacion,
        telefono=proveedor.telefono,
        fax=proveedor.fax,
        contacto=proveedor.contacto,
        tipo_proveedor=proveedor.tipo_proveedor,
        email=proveedor.email,
        sitio_web=proveedor.sitio_web,
        condiciones_pago=proveedor.condiciones_pago,
        calificacion=proveedor.calificacion,
        notas=proveedor.notas,
        created_at=proveedor.created_at,
        updated_at=proveedor.updated_at
    )

    return ResponseEnvelope(data=proveedor_response)


@router.put("/{proveedor_id}", response_model=ResponseEnvelope[ProveedorResponse])
async def update_proveedor(
    proveedor_id: uuid.UUID,
    proveedor_data: ProveedorUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[ProveedorResponse]:
    """Actualizar proveedor."""
    try:
        proveedor = await ProveedorService.update_proveedor(db, proveedor_id, proveedor_data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

    if not proveedor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Proveedor no encontrado"
        )

    proveedor_response = ProveedorResponse(
        id=str(proveedor.id),
        codigo_proveedor=proveedor.codigo_proveedor,
        identificacion_tributaria=proveedor.identificacion_tributaria,
        documento_identidad=proveedor.documento_identidad,
        razon_social=proveedor.razon_social,
        direccion=proveedor.direccion,
        ubicacion=proveedor.ubicacion,
        telefono=proveedor.telefono,
        fax=proveedor.fax,
        contacto=proveedor.contacto,
        tipo_proveedor=proveedor.tipo_proveedor,
        email=proveedor.email,
        sitio_web=proveedor.sitio_web,
        condiciones_pago=proveedor.condiciones_pago,
        calificacion=proveedor.calificacion,
        notas=proveedor.notas,
        created_at=proveedor.created_at,
        updated_at=proveedor.updated_at
    )

    return ResponseEnvelope(data=proveedor_response)


@router.delete("/{proveedor_id}", response_model=ResponseEnvelope[dict])
async def delete_proveedor(
    proveedor_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[dict]:
    """
    WHY: Soft delete de proveedor.
         No eliminar físicamente para mantener historial de compras.
    """
    # WHY: Solo admins pueden eliminar proveedores
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden eliminar proveedores"
        )

    success = await ProveedorService.delete_proveedor(db, proveedor_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Proveedor no encontrado"
        )

    return ResponseEnvelope(data={"message": "Proveedor eliminado exitosamente"})


@router.post("/{proveedor_id}/reactivate", response_model=ResponseEnvelope[dict])
async def reactivate_proveedor(
    proveedor_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[dict]:
    """Reactivar proveedor eliminado (soft delete)."""
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden reactivar proveedores"
        )
    success = await ProveedorService.reactivate_proveedor(db, proveedor_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Proveedor no encontrado o no está eliminado"
        )
    return ResponseEnvelope(data={"message": "Proveedor reactivado exitosamente"})
