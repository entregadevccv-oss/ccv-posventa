"""
src/api/citas.py

WHY: Endpoints REST para gestion de citas del taller.
     CRUD completo con filtros, confirmacion, cancelacion y disponibilidad.

Responsabilidad unica: endpoints HTTP de citas.
NO hace: logica de negocio (usa services/), validaciones (usa schemas/).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.citas import (
    CitaCancelRequest,
    CitaCreate,
    CitaListItem,
    CitaReprogramarRequest,
    CitaResponse,
    CitaUpdate,
)
from src.schemas.common import PaginatedResponse, PaginationMeta, PaginationParams, ResponseEnvelope
from src.services.citas import CitaService

router = APIRouter()


def _cita_to_response(cita) -> CitaResponse:
    """
    WHY: Funcion auxiliar para convertir modelo ORM a schema de respuesta.
         Centraliza la logica de mapeo incluyendo campos calculados.
    """
    return CitaResponse(
        id=cita.id,
        cliente_id=cita.cliente_id,
        vehiculo_id=cita.vehiculo_id,
        servicio_id=cita.servicio_id,
        tecnico_id=cita.tecnico_id,
        fecha_hora=cita.fecha_hora,
        duracion_estimada_horas=cita.duracion_estimada_horas,
        estado=cita.estado,
        motivo_consulta=cita.motivo_consulta,
        notas_especiales=cita.notas_especiales,
        confirmada_cliente=cita.confirmada_cliente,
        fecha_confirmacion=cita.fecha_confirmacion,
        recordatorio_enviado=cita.recordatorio_enviado,
        fecha_recordatorio=cita.fecha_recordatorio,
        motivo_cancelacion=cita.motivo_cancelacion,
        cancelada_por=cita.cancelada_por,
        created_at=cita.created_at,
        updated_at=cita.updated_at,
        fecha_fin_estimada=cita.fecha_fin_estimada,
        puede_cancelar=cita.puede_cancelar,
        esta_vencida=cita.esta_vencida,
        cliente_nombre=cita.cliente.razon_social,
        vehiculo_descripcion=cita.vehiculo.descripcion_completa,
        servicio_nombre=cita.servicio.nombre,
        tecnico_nombre=cita.tecnico.nombre_completo if cita.tecnico else None,
    )


@router.get("/", response_model=PaginatedResponse[CitaListItem])
async def list_citas(
    pagination: Annotated[PaginationParams, Depends()],
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    estado: Annotated[str | None, Query(description="Filtrar por estado")] = None,
    fecha_desde: Annotated[datetime | None, Query(description="Fecha de inicio del rango")] = None,
    fecha_hasta: Annotated[datetime | None, Query(description="Fecha de fin del rango")] = None,
    cliente_id: Annotated[uuid.UUID | None, Query(description="Filtrar por cliente")] = None,
) -> PaginatedResponse[CitaListItem]:
    """
    WHY: Listar citas con filtros opcionales.
         Soporta filtrado por estado, rango de fechas y cliente.
    """
    citas, total = await CitaService.list_citas(
        db, pagination, estado=estado,
        fecha_desde=fecha_desde, fecha_hasta=fecha_hasta,
        cliente_id=cliente_id,
    )

    items = [
        CitaListItem(
            id=c.id,
            cliente_id=c.cliente_id,
            vehiculo_id=c.vehiculo_id,
            servicio_id=c.servicio_id,
            tecnico_id=c.tecnico_id,
            fecha_hora=c.fecha_hora,
            duracion_estimada_horas=c.duracion_estimada_horas,
            estado=c.estado,
            puede_cancelar=c.puede_cancelar,
            cliente_nombre=c.cliente.razon_social,
            vehiculo_descripcion=c.vehiculo.descripcion_completa,
            servicio_nombre=c.servicio.nombre,
            tecnico_nombre=c.tecnico.nombre_completo if c.tecnico else None,
        )
        for c in citas
    ]

    total_pages = (total + pagination.per_page - 1) // pagination.per_page
    meta = PaginationMeta(
        page=pagination.page,
        per_page=pagination.per_page,
        total=total,
        total_pages=total_pages,
    )
    return PaginatedResponse(data=items, meta=meta)


@router.get("/hoy", response_model=ResponseEnvelope[list[CitaResponse]])
async def get_citas_hoy(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[list[CitaResponse]]:
    """
    WHY: Vista rapida de las citas del dia para el personal del taller.
    """
    citas = await CitaService.get_citas_hoy(db)
    items = [_cita_to_response(c) for c in citas]
    return ResponseEnvelope(data=items)


@router.get("/disponibilidad", response_model=ResponseEnvelope[list[dict]])
async def get_disponibilidad(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    fecha: Annotated[date, Query(description="Fecha para consultar disponibilidad (YYYY-MM-DD)")],
    tecnico_id: Annotated[uuid.UUID | None, Query(description="Filtrar slots por tecnico")] = None,
) -> ResponseEnvelope[list[dict]]:
    """
    WHY: Consultar slots disponibles para programar citas.
         Esencial para que el personal elija horarios sin conflictos.
    """
    slots = await CitaService.get_disponibilidad(db, fecha, tecnico_id=tecnico_id)
    return ResponseEnvelope(data=slots)


@router.get("/{cita_id}", response_model=ResponseEnvelope[CitaResponse])
async def get_cita(
    cita_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[CitaResponse]:
    """Obtener cita por ID con informacion completa."""
    cita = await CitaService.get_by_id(db, cita_id)
    if not cita:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cita no encontrada",
        )
    return ResponseEnvelope(data=_cita_to_response(cita))


@router.post("/", response_model=ResponseEnvelope[CitaResponse], status_code=status.HTTP_201_CREATED)
async def create_cita(
    cita_data: CitaCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[CitaResponse]:
    """
    WHY: Crear nueva cita validando que el vehiculo pertenece al cliente
         y que el servicio solicitado existe y esta activo.
    """
    try:
        cita = await CitaService.create_cita(db, cita_data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    cita_completa = await CitaService.get_by_id(db, cita.id)
    return ResponseEnvelope(data=_cita_to_response(cita_completa))


@router.put("/{cita_id}", response_model=ResponseEnvelope[CitaResponse])
async def update_cita(
    cita_id: uuid.UUID,
    cita_data: CitaUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[CitaResponse]:
    """Actualizar datos de una cita existente."""
    cita = await CitaService.update_cita(db, cita_id, cita_data)
    if not cita:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cita no encontrada",
        )
    return ResponseEnvelope(data=_cita_to_response(cita))


@router.post("/{cita_id}/confirmar", response_model=ResponseEnvelope[CitaResponse])
async def confirmar_cita(
    cita_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[CitaResponse]:
    """
    WHY: Confirmar asistencia a la cita.
         Aplicable a citas en estado 'agendada' o 'reprogramada'.
    """
    try:
        cita = await CitaService.confirmar_cita(db, cita_id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    if not cita:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cita no encontrada",
        )
    return ResponseEnvelope(data=_cita_to_response(cita))


@router.post("/{cita_id}/cancelar", response_model=ResponseEnvelope[CitaResponse])
async def cancelar_cita(
    cita_id: uuid.UUID,
    cancel_data: CitaCancelRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[CitaResponse]:
    """
    WHY: Cancelar una cita con registro de motivo.
         Aplicable a citas en estados 'agendada', 'confirmada' o 'reprogramada'.
    """
    try:
        cita = await CitaService.cancelar_cita(
            db, cita_id,
            motivo=cancel_data.motivo_cancelacion,
            cancelada_por=cancel_data.cancelada_por,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    if not cita:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cita no encontrada",
        )
    return ResponseEnvelope(data=_cita_to_response(cita))


@router.post("/{cita_id}/reprogramar", response_model=ResponseEnvelope[CitaResponse])
async def reprogramar_cita(
    cita_id: uuid.UUID,
    reprogramar_data: CitaReprogramarRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[CitaResponse]:
    """
    WHY: Reprogramar una cita a un nuevo horario, validando disponibilidad.
         Aplicable a citas en estados 'agendada', 'confirmada' o 'reprogramada'.
    """
    try:
        cita = await CitaService.reprogramar_cita(db, cita_id, reprogramar_data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    if not cita:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cita no encontrada",
        )
    return ResponseEnvelope(data=_cita_to_response(cita))


@router.post("/{cita_id}/completar", response_model=ResponseEnvelope[CitaResponse])
async def completar_cita(
    cita_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[CitaResponse]:
    """
    WHY: Marcar cita como completada una vez el servicio fue atendido.
    """
    try:
        cita = await CitaService.completar_cita(db, cita_id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    if not cita:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cita no encontrada",
        )
    return ResponseEnvelope(data=_cita_to_response(cita))
