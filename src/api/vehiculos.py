"""
src/api/vehiculos.py

WHY: Endpoints REST para gestión de vehículos del taller — Fase 2
     (Vehículo) de docs/CTI_Implementacion_Escenarios.md.
     CRUD completo con búsqueda, mantenimiento y alertas.

Responsabilidad única: endpoints HTTP de vehículos.
NO hace: lógica de negocio (usa services/), validaciones (usa schemas/).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.common import PaginatedResponse, PaginationMeta, PaginationParams, ResponseEnvelope
from src.schemas.vehiculos import (
    VehiculoCreate,
    VehiculoListItem,
    VehiculoMantenimiento,
    VehiculoRegistroRapido,
    VehiculoResponse,
    VehiculoUpdate,
    VehiculoWithCliente,
)
from src.services.vehiculos import VehiculoService

router = APIRouter()


def _to_list_item(vehiculo) -> VehiculoListItem:
    return VehiculoListItem(
        id=vehiculo.id,
        propietario_id=vehiculo.propietario_id,
        patente=vehiculo.patente,
        color_nombre=vehiculo.color.nombre if vehiculo.color else None,
        kilometraje=vehiculo.kilometraje,
        estado=vehiculo.estado,
        descripcion_completa=vehiculo.descripcion_completa,
        necesita_servicio=vehiculo.necesita_servicio,
        datos_completos=vehiculo.datos_completos,
        created_at=vehiculo.created_at,
    )


def _to_response(vehiculo) -> VehiculoResponse:
    return VehiculoResponse.model_validate(vehiculo)


def _to_with_cliente(vehiculo) -> VehiculoWithCliente:
    """
    WHY (QA Yasmin #38): VehiculoWithCliente agrega campos derivados del
         propietario (nombre siempre presente; identificación/teléfono solo
         si el propietario está enlazado a un Cliente) — no se pueden
         resolver con model_validate(from_attributes=True) solo, hay que
         fusionarlos.
    """
    propietario = vehiculo.propietario
    cliente = propietario.cliente
    base = VehiculoResponse.model_validate(vehiculo).model_dump()
    return VehiculoWithCliente(
        **base,
        propietario_nombre=propietario.nombre,
        propietario_identificacion=cliente.numero_identificacion if cliente else None,
        propietario_telefono=cliente.telefono if cliente else None,
        propietario_cliente_id=propietario.cliente_id,
    )


@router.get("/", response_model=PaginatedResponse[VehiculoListItem])
async def list_vehiculos(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends()] = PaginationParams(),
    cliente_id: Annotated[uuid.UUID | None, Query(description="Filtrar por cliente")] = None,
    datos_completos: Annotated[
        bool | None, Query(description="Filtrar por registros completos/incompletos (Fase 2 WhatsApp)")
    ] = None,
) -> PaginatedResponse[VehiculoListItem]:
    """
    WHY: Listar vehículos con paginación.
         Opcionalmente filtrados por cliente específico y/o datos_completos.
    """
    vehiculos, total = await VehiculoService.list_vehiculos(db, pagination, cliente_id, datos_completos)

    total_pages = (total + pagination.per_page - 1) // pagination.per_page
    meta = PaginationMeta(
        page=pagination.page,
        per_page=pagination.per_page,
        total=total,
        total_pages=total_pages
    )

    return PaginatedResponse(data=[_to_list_item(v) for v in vehiculos], meta=meta)


@router.get(
    "/placa/{placa}",
    response_model=ResponseEnvelope[VehiculoWithCliente],
    summary="Buscar vehículo por placa (RN-VEH-010 / M1 — ingreso rápido en recepción)",
)
async def get_vehiculo_by_placa(
    placa: str,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[VehiculoWithCliente]:
    """
    Busca un vehículo por su placa/patente.
    WHY: RN-VEH-010 — la placa es también el criterio de consulta,
         actualización y recepción; es el identificador que el asesor
         recibe primero del cliente.
    """
    vehiculo = await VehiculoService.get_by_patente(db, placa)
    if not vehiculo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró vehículo con placa '{placa}'"
        )
    return ResponseEnvelope(data=_to_with_cliente(vehiculo))


@router.get("/search", response_model=PaginatedResponse[VehiculoListItem])
async def search_vehiculos(
    q: Annotated[str, Query(min_length=2, description="Término de búsqueda")],
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    campo: Annotated[str, Query(description="Campo a buscar")] = "patente",
    cliente_id: Annotated[uuid.UUID | None, Query(description="Filtrar por cliente")] = None,
    pagination: Annotated[PaginationParams, Depends()] = PaginationParams()
) -> PaginatedResponse[VehiculoListItem]:
    """
    WHY: Buscar vehículos por diferentes campos.
         Esencial para encontrar vehículos rápidamente en el taller.
    """
    campos_permitidos = {"patente", "vin", "motor", "cliente", "all"}
    if campo not in campos_permitidos:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Campo debe ser uno de: {', '.join(campos_permitidos)}"
        )

    vehiculos, total = await VehiculoService.search_vehiculos(
        db, q, campo, cliente_id, pagination
    )

    total_pages = (total + pagination.per_page - 1) // pagination.per_page
    meta = PaginationMeta(
        page=pagination.page,
        per_page=pagination.per_page,
        total=total,
        total_pages=total_pages
    )

    return PaginatedResponse(data=[_to_list_item(v) for v in vehiculos], meta=meta)


@router.get("/pendientes-servicio", response_model=PaginatedResponse[VehiculoWithCliente])
async def get_vehiculos_pendientes_servicio(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends()] = PaginationParams()
) -> PaginatedResponse[VehiculoWithCliente]:
    """
    WHY: Obtener vehículos que necesitan servicio según kilometraje.
         Dashboard de alertas para gestión proactiva del taller.
    """
    vehiculos, total = await VehiculoService.get_vehiculos_pendientes_servicio(db, pagination)

    total_pages = (total + pagination.per_page - 1) // pagination.per_page
    meta = PaginationMeta(
        page=pagination.page,
        per_page=pagination.per_page,
        total=total,
        total_pages=total_pages
    )

    return PaginatedResponse(data=[_to_with_cliente(v) for v in vehiculos], meta=meta)


@router.post("/", response_model=ResponseEnvelope[VehiculoResponse])
async def create_vehiculo(
    vehiculo_data: VehiculoCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
) -> ResponseEnvelope[VehiculoResponse]:
    """
    WHY: Crear nuevo vehículo. VEH002 (RN-VEH-010): si la placa ya existe,
         NO se crea un duplicado — se retorna el existente con 200 en vez
         de 201, para que el frontend lo cargue y permita actualizar.
    """
    try:
        vehiculo, creado = await VehiculoService.create_vehiculo(db, vehiculo_data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    response.status_code = status.HTTP_201_CREATED if creado else status.HTTP_200_OK
    return ResponseEnvelope(data=_to_response(vehiculo))


@router.post(
    "/registro-rapido",
    response_model=ResponseEnvelope[VehiculoResponse],
)
async def registro_rapido_vehiculo(
    data: VehiculoRegistroRapido,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
) -> ResponseEnvelope[VehiculoResponse]:
    """
    WHY: Fase 2 (agente WhatsApp) — registro mínimo (solo placa) para un
         vehículo nuevo al agendar cita. Mismo patrón VEH002 que create_vehiculo:
         si la placa ya existe, se retorna el existente (200) en vez de crear
         un duplicado (201).
    """
    try:
        vehiculo, creado = await VehiculoService.crear_vehiculo_rapido(db, data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    response.status_code = status.HTTP_201_CREATED if creado else status.HTTP_200_OK
    return ResponseEnvelope(data=_to_response(vehiculo))


@router.get("/{vehiculo_id}", response_model=ResponseEnvelope[VehiculoWithCliente])
async def get_vehiculo(
    vehiculo_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[VehiculoWithCliente]:
    """Obtener vehículo por ID con información del cliente."""
    vehiculo = await VehiculoService.get_by_id(db, vehiculo_id)
    if not vehiculo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehículo no encontrado")
    return ResponseEnvelope(data=_to_with_cliente(vehiculo))


@router.put("/{vehiculo_id}", response_model=ResponseEnvelope[VehiculoResponse])
async def update_vehiculo(
    vehiculo_id: uuid.UUID,
    vehiculo_data: VehiculoUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[VehiculoResponse]:
    """
    Actualizar vehículo (VEH005 — vin/motor editables libremente).
    WHY (QA Yasmin #32): marcar el vehículo como 'inactivo' está
    restringido a rol Administrador — es la vía alterna cuando la placa
    quedó mal y el vehículo ya tiene órdenes de trabajo (no se puede editar
    la placa en ese caso, ver VehiculoService._tiene_ordenes_asociadas).
    """
    if vehiculo_data.estado == "inactivo" and not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden inactivar un vehículo"
        )

    try:
        vehiculo = await VehiculoService.update_vehiculo(db, vehiculo_id, vehiculo_data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if not vehiculo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehículo no encontrado")
    return ResponseEnvelope(data=_to_response(vehiculo))


@router.put("/{vehiculo_id}/mantenimiento", response_model=ResponseEnvelope[VehiculoResponse])
async def update_mantenimiento_vehiculo(
    vehiculo_id: uuid.UUID,
    mantenimiento_data: VehiculoMantenimiento,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[VehiculoResponse]:
    """
    WHY: Actualizar información de mantenimiento de vehículo.
         Endpoint especializado para operaciones comunes del taller.
    """
    vehiculo = await VehiculoService.update_mantenimiento(db, vehiculo_id, mantenimiento_data)
    if not vehiculo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehículo no encontrado")
    return ResponseEnvelope(data=_to_response(vehiculo))


@router.delete("/{vehiculo_id}", response_model=ResponseEnvelope[dict])
async def delete_vehiculo(
    vehiculo_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[dict]:
    """
    WHY: Soft delete de vehículo.
         No eliminar físicamente para mantener historial.
    """
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden eliminar vehículos"
        )

    try:
        success = await VehiculoService.delete_vehiculo(db, vehiculo_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehículo no encontrado")

    return ResponseEnvelope(data={"message": "Vehículo eliminado exitosamente"})


@router.post("/{vehiculo_id}/reactivate", response_model=ResponseEnvelope[dict])
async def reactivate_vehiculo(
    vehiculo_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[dict]:
    """Reactivar vehículo eliminado (soft delete)."""
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden reactivar vehículos"
        )
    success = await VehiculoService.reactivate_vehiculo(db, vehiculo_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehículo no encontrado o no está eliminado"
        )
    return ResponseEnvelope(data={"message": "Vehículo reactivado exitosamente"})
