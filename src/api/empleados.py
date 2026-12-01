"""
src/api/empleados.py

WHY: Endpoints REST para gestión de empleados del taller.
     CRUD completo con paginación, filtros y endpoint de disponibles.

Responsabilidad única: endpoints HTTP de empleados.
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
from src.schemas.empleados import (
    EmpleadoCreate,
    EmpleadoListItem,
    EmpleadoResponse,
    EmpleadoUpdate,
)
from src.services.empleados import EmpleadoService

router = APIRouter()


def _build_empleado_response(empleado) -> EmpleadoResponse:
    """
    WHY: Helper para construir EmpleadoResponse desde modelo ORM.
         Evita repetición al construir la respuesta en múltiples endpoints.
    """
    return EmpleadoResponse(
        id=str(empleado.id),
        usuario_id=empleado.usuario_id,
        codigo_empleado=empleado.codigo_empleado,
        cedula=empleado.cedula,
        nombre_completo=empleado.nombre_completo,
        telefono=empleado.telefono,
        email=empleado.email,
        direccion=empleado.direccion,
        cargo=empleado.cargo,
        especialidades=empleado.especialidades,
        nivel_experiencia=empleado.nivel_experiencia,
        fecha_ingreso=empleado.fecha_ingreso,
        salario_base=empleado.salario_base,
        activo=empleado.activo,
        puede_recibir_ordenes=empleado.puede_recibir_ordenes,
        certificaciones=empleado.certificaciones,
        licencia_conducir=empleado.licencia_conducir,
        seniority_id=empleado.seniority_id,
        seniority_nombre=empleado.seniority.nombre if empleado.seniority else None,
        seniority_porcentaje_comision=empleado.seniority.porcentaje_comision if empleado.seniority else None,
        anos_experiencia=getattr(empleado, "años_experiencia", 0),
        created_at=empleado.created_at,
        updated_at=empleado.updated_at
    )


@router.get("/", response_model=PaginatedResponse[EmpleadoListItem])
async def list_empleados(
    pagination: Annotated[PaginationParams, Depends()],
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    activo: Annotated[bool, Query(description="Filtrar por estado activo")] = True,
    cargo: Annotated[str | None, Query(description="Filtrar por cargo")] = None
) -> PaginatedResponse[EmpleadoListItem]:
    """
    WHY: Listar empleados con paginación y filtros opcionales.
         Lista resumida para performance en UI.
    """
    empleados, total = await EmpleadoService.list_empleados(db, pagination, activo, cargo)

    empleado_items = [
        EmpleadoListItem(
            id=str(e.id),
            codigo_empleado=e.codigo_empleado,
            nombre_completo=e.nombre_completo,
            cargo=e.cargo,
            especialidades=e.especialidades,
            nivel_experiencia=e.nivel_experiencia,
            tipo_tecnico=e.tipo_tecnico,
            seniority_nombre=e.seniority.nombre if e.seniority else None,
            activo=e.activo,
            puede_recibir_ordenes=e.puede_recibir_ordenes,
            created_at=e.created_at
        )
        for e in empleados
    ]

    total_pages = (total + pagination.per_page - 1) // pagination.per_page
    meta = PaginationMeta(
        page=pagination.page,
        per_page=pagination.per_page,
        total=total,
        total_pages=total_pages
    )

    return PaginatedResponse(data=empleado_items, meta=meta)


@router.get("/disponibles", response_model=PaginatedResponse[EmpleadoListItem])
async def list_empleados_disponibles(
    pagination: Annotated[PaginationParams, Depends()],
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> PaginatedResponse[EmpleadoListItem]:
    """
    WHY: Listar empleados que pueden recibir órdenes de trabajo.
         Usado al asignar técnicos a órdenes de trabajo nuevas.
    """
    empleados, total = await EmpleadoService.list_disponibles(db, pagination)

    empleado_items = [
        EmpleadoListItem(
            id=str(e.id),
            codigo_empleado=e.codigo_empleado,
            nombre_completo=e.nombre_completo,
            cargo=e.cargo,
            especialidades=e.especialidades,
            nivel_experiencia=e.nivel_experiencia,
            tipo_tecnico=e.tipo_tecnico,
            seniority_nombre=e.seniority.nombre if e.seniority else None,
            activo=e.activo,
            puede_recibir_ordenes=e.puede_recibir_ordenes,
            created_at=e.created_at
        )
        for e in empleados
    ]

    total_pages = (total + pagination.per_page - 1) // pagination.per_page
    meta = PaginationMeta(
        page=pagination.page,
        per_page=pagination.per_page,
        total=total,
        total_pages=total_pages
    )

    return PaginatedResponse(data=empleado_items, meta=meta)


@router.get("/{empleado_id}", response_model=ResponseEnvelope[EmpleadoResponse])
async def get_empleado(
    empleado_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[EmpleadoResponse]:
    """Obtener empleado por ID."""
    empleado = await EmpleadoService.get_by_id(db, empleado_id)
    if not empleado:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Empleado no encontrado"
        )

    return ResponseEnvelope(data=_build_empleado_response(empleado))


@router.post("/", response_model=ResponseEnvelope[EmpleadoResponse], status_code=status.HTTP_201_CREATED)
async def create_empleado(
    empleado_data: EmpleadoCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[EmpleadoResponse]:
    """Registrar nuevo empleado en el taller."""
    try:
        empleado = await EmpleadoService.create_empleado(db, empleado_data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

    return ResponseEnvelope(data=_build_empleado_response(empleado))


@router.put("/{empleado_id}", response_model=ResponseEnvelope[EmpleadoResponse])
async def update_empleado(
    empleado_id: uuid.UUID,
    empleado_data: EmpleadoUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[EmpleadoResponse]:
    """Actualizar datos de empleado."""
    try:
        empleado = await EmpleadoService.update_empleado(db, empleado_id, empleado_data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

    if not empleado:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Empleado no encontrado"
        )

    return ResponseEnvelope(data=_build_empleado_response(empleado))


@router.delete("/{empleado_id}", response_model=ResponseEnvelope[dict])
async def delete_empleado(
    empleado_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[dict]:
    """
    WHY: Soft delete de empleado.
         No eliminar físicamente para mantener historial de órdenes de trabajo.
    """
    # WHY: Solo admins pueden eliminar empleados
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden eliminar empleados"
        )

    success = await EmpleadoService.delete_empleado(db, empleado_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Empleado no encontrado"
        )

    return ResponseEnvelope(data={"message": "Empleado eliminado exitosamente"})


@router.post("/{empleado_id}/reactivate", response_model=ResponseEnvelope[dict])
async def reactivate_empleado(
    empleado_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[dict]:
    """Reactivar empleado eliminado (soft delete)."""
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden reactivar empleados"
        )
    success = await EmpleadoService.reactivate_empleado(db, empleado_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Empleado no encontrado o no está eliminado"
        )
    return ResponseEnvelope(data={"message": "Empleado reactivado exitosamente"})
