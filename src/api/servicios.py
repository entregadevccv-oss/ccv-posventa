"""
src/api/servicios.py

WHY: Endpoints REST para gestión del catálogo de servicios del taller.
     CRUD completo con búsqueda, filtros y endpoint de mantenimiento preventivo.

Responsabilidad única: endpoints HTTP de servicios.
NO hace: lógica de negocio (usa services/), validaciones (usa schemas/).
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.common import PaginatedResponse, PaginationMeta, PaginationParams, ResponseEnvelope
from src.schemas.servicios import (
    ServicioCreate,
    ServicioListItem,
    ServicioResponse,
    ServicioUpdate,
)
from src.services.servicios import ServicioService

router = APIRouter()


def _build_servicio_response(servicio) -> ServicioResponse:
    """
    WHY: Helper para construir ServicioResponse desde modelo ORM.
         Evita repetición al construir la respuesta en múltiples endpoints.
    """
    return ServicioResponse(
        id=str(servicio.id),
        codigo_servicio=servicio.codigo_servicio,
        nombre=servicio.nombre,
        descripcion=servicio.descripcion,
        categoria=servicio.categoria,
        subcategoria=servicio.subcategoria,
        precio_mano_obra=servicio.precio_mano_obra,
        precio_por_hora=servicio.precio_por_hora,
        tiempo_estimado_horas=servicio.tiempo_estimado_horas,
        tiempo_minimo_horas=servicio.tiempo_minimo_horas,
        nivel_complejidad=servicio.nivel_complejidad,
        especialidad_requerida=servicio.especialidad_requerida,
        herramientas_especiales=servicio.herramientas_especiales,
        activo=servicio.activo,
        requiere_cita=servicio.requiere_cita,
        disponible_walk_in=servicio.disponible_walk_in,
        es_mantenimiento_preventivo=servicio.es_mantenimiento_preventivo,
        intervalo_km=servicio.intervalo_km,
        intervalo_meses=servicio.intervalo_meses,
        garantia_dias=servicio.garantia_dias,
        garantia_km=servicio.garantia_km,
        precio_total_estimado=Decimal(str(servicio.precio_total_estimado)),
        created_at=servicio.created_at,
        updated_at=servicio.updated_at
    )


@router.get("/", response_model=PaginatedResponse[ServicioListItem])
async def list_servicios(
    pagination: Annotated[PaginationParams, Depends()],
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    categoria: Annotated[str | None, Query(description="Filtrar por categoría")] = None,
    activo: Annotated[bool, Query(description="Filtrar por estado activo")] = True
) -> PaginatedResponse[ServicioListItem]:
    """
    WHY: Listar servicios con paginación y filtros opcionales.
         Lista resumida para performance en UI.
    """
    servicios, total = await ServicioService.list_servicios(db, pagination, categoria, activo)

    servicio_items = [
        ServicioListItem(
            id=str(s.id),
            codigo_servicio=s.codigo_servicio,
            nombre=s.nombre,
            categoria=s.categoria,
            precio_mano_obra=s.precio_mano_obra,
            precio_por_hora=s.precio_por_hora,
            tiempo_estimado_horas=s.tiempo_estimado_horas,
            activo=s.activo,
            es_mantenimiento_preventivo=s.es_mantenimiento_preventivo,
            created_at=s.created_at
        )
        for s in servicios
    ]

    total_pages = (total + pagination.per_page - 1) // pagination.per_page
    meta = PaginationMeta(
        page=pagination.page,
        per_page=pagination.per_page,
        total=total,
        total_pages=total_pages
    )

    return PaginatedResponse(data=servicio_items, meta=meta)


@router.get("/search", response_model=PaginatedResponse[ServicioListItem])
async def search_servicios(
    q: Annotated[str, Query(min_length=2, description="Término de búsqueda")],
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends()] = PaginationParams()
) -> PaginatedResponse[ServicioListItem]:
    """
    WHY: Buscar servicios en nombre, código, categoría y descripción.
         Esencial para encontrar servicios rápidamente al crear órdenes.
    """
    servicios, total = await ServicioService.search_servicios(db, q, pagination)

    servicio_items = [
        ServicioListItem(
            id=str(s.id),
            codigo_servicio=s.codigo_servicio,
            nombre=s.nombre,
            categoria=s.categoria,
            precio_mano_obra=s.precio_mano_obra,
            precio_por_hora=s.precio_por_hora,
            tiempo_estimado_horas=s.tiempo_estimado_horas,
            activo=s.activo,
            es_mantenimiento_preventivo=s.es_mantenimiento_preventivo,
            created_at=s.created_at
        )
        for s in servicios
    ]

    total_pages = (total + pagination.per_page - 1) // pagination.per_page
    meta = PaginationMeta(
        page=pagination.page,
        per_page=pagination.per_page,
        total=total,
        total_pages=total_pages
    )

    return PaginatedResponse(data=servicio_items, meta=meta)


@router.get("/mantenimiento-preventivo", response_model=PaginatedResponse[ServicioListItem])
async def list_mantenimiento_preventivo(
    pagination: Annotated[PaginationParams, Depends()],
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> PaginatedResponse[ServicioListItem]:
    """
    WHY: Listar solo servicios de mantenimiento preventivo.
         Usado para planes de mantenimiento y recordatorios automáticos.
    """
    servicios, total = await ServicioService.list_mantenimiento_preventivo(db, pagination)

    servicio_items = [
        ServicioListItem(
            id=str(s.id),
            codigo_servicio=s.codigo_servicio,
            nombre=s.nombre,
            categoria=s.categoria,
            precio_mano_obra=s.precio_mano_obra,
            precio_por_hora=s.precio_por_hora,
            tiempo_estimado_horas=s.tiempo_estimado_horas,
            activo=s.activo,
            es_mantenimiento_preventivo=s.es_mantenimiento_preventivo,
            created_at=s.created_at
        )
        for s in servicios
    ]

    total_pages = (total + pagination.per_page - 1) // pagination.per_page
    meta = PaginationMeta(
        page=pagination.page,
        per_page=pagination.per_page,
        total=total,
        total_pages=total_pages
    )

    return PaginatedResponse(data=servicio_items, meta=meta)


@router.get("/{servicio_id}", response_model=ResponseEnvelope[ServicioResponse])
async def get_servicio(
    servicio_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[ServicioResponse]:
    """Obtener servicio por ID."""
    servicio = await ServicioService.get_by_id(db, servicio_id)
    if not servicio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Servicio no encontrado"
        )

    return ResponseEnvelope(data=_build_servicio_response(servicio))


@router.post("/", response_model=ResponseEnvelope[ServicioResponse], status_code=status.HTTP_201_CREATED)
async def create_servicio(
    servicio_data: ServicioCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[ServicioResponse]:
    """Crear nuevo servicio en el catálogo."""
    try:
        servicio = await ServicioService.create_servicio(db, servicio_data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

    return ResponseEnvelope(data=_build_servicio_response(servicio))


@router.put("/{servicio_id}", response_model=ResponseEnvelope[ServicioResponse])
async def update_servicio(
    servicio_id: uuid.UUID,
    servicio_data: ServicioUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[ServicioResponse]:
    """Actualizar servicio del catálogo."""
    try:
        servicio = await ServicioService.update_servicio(db, servicio_id, servicio_data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

    if not servicio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Servicio no encontrado"
        )

    return ResponseEnvelope(data=_build_servicio_response(servicio))


@router.delete("/{servicio_id}", response_model=ResponseEnvelope[dict])
async def delete_servicio(
    servicio_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[dict]:
    """
    WHY: Soft delete de servicio.
         No eliminar físicamente para mantener historial de órdenes de trabajo.
    """
    # WHY: Solo admins pueden eliminar servicios del catálogo
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden eliminar servicios"
        )

    success = await ServicioService.delete_servicio(db, servicio_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Servicio no encontrado"
        )

    return ResponseEnvelope(data={"message": "Servicio eliminado exitosamente"})


@router.post("/{servicio_id}/reactivate", response_model=ResponseEnvelope[dict])
async def reactivate_servicio(
    servicio_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[dict]:
    """Reactivar servicio eliminado (soft delete)."""
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden reactivar servicios"
        )
    success = await ServicioService.reactivate_servicio(db, servicio_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Servicio no encontrado o no está eliminado"
        )
    return ResponseEnvelope(data={"message": "Servicio reactivado exitosamente"})
