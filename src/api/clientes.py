"""
src/api/clientes.py

WHY: Endpoints REST para gestión de clientes — Fase 1 (Cliente) de
     docs/CTI_Implementacion_Escenarios.md.

Responsabilidad única: endpoints HTTP de clientes.
NO hace: lógica de negocio (usa services/), validaciones (usa schemas/).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.clientes import (
    ClienteCreate,
    ClienteListItem,
    ClienteRegistroRapido,
    ClienteResponse,
    ClienteUpdate,
)
from src.schemas.common import PaginatedResponse, PaginationMeta, PaginationParams, ResponseEnvelope
from src.services.clientes import ClienteService

router = APIRouter()


def _to_list_item(cliente) -> ClienteListItem:
    return ClienteListItem(
        id=cliente.id,
        numero_identificacion=cliente.numero_identificacion,
        razon_social=cliente.razon_social,
        telefono=cliente.telefono,
        email=cliente.email,
        datos_completos=cliente.datos_completos,
        created_at=cliente.created_at,
    )


@router.get("/", response_model=PaginatedResponse[ClienteListItem])
async def list_clientes(
    pagination: Annotated[PaginationParams, Depends()],
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    identificacion: Annotated[
        str | None, Query(description="RN-CLI-007: buscar por número de identificación")
    ] = None,
    razon_social: Annotated[
        str | None, Query(description="RN-CLI-008: buscar por razón social")
    ] = None,
    datos_completos: Annotated[
        bool | None, Query(description="Filtrar por registros completos/incompletos (Fase 2 WhatsApp)")
    ] = None,
) -> PaginatedResponse[ClienteListItem]:
    """
    WHY: Listar clientes con paginación, o buscar por identificación/razón
         social (CL001 happy path, CL002 múltiples coincidencias, CL003 sin
         resultados). Si no se pasan filtros, se comporta como listado normal.
    """
    if identificacion or razon_social:
        clientes = await ClienteService.buscar(db, identificacion, razon_social)
        total = len(clientes)
        meta = PaginationMeta(page=1, per_page=max(total, 1), total=total, total_pages=1)
        return PaginatedResponse(data=[_to_list_item(c) for c in clientes], meta=meta)

    clientes, total = await ClienteService.list_clientes(db, pagination, datos_completos)
    total_pages = (total + pagination.per_page - 1) // pagination.per_page
    meta = PaginationMeta(
        page=pagination.page,
        per_page=pagination.per_page,
        total=total,
        total_pages=total_pages
    )
    return PaginatedResponse(data=[_to_list_item(c) for c in clientes], meta=meta)


@router.post("/", response_model=ResponseEnvelope[ClienteResponse])
async def create_cliente(
    cliente_data: ClienteCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
) -> ResponseEnvelope[ClienteResponse]:
    """
    WHY: Crear cliente nuevo. CL013 (RN-CLI-002/RN-CLI-009): si ya existe un
         cliente con esa (tipo_identificacion, numero_identificacion), NO se
         crea un duplicado — se retorna el existente con 200 en vez de 201,
         para que el frontend lo cargue y permita actualizar.
    """
    try:
        cliente, creado = await ClienteService.create_cliente(db, cliente_data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    response.status_code = status.HTTP_201_CREATED if creado else status.HTTP_200_OK
    return ResponseEnvelope(data=ClienteResponse.model_validate(cliente))


# WHY: rutas estáticas ("/registro-rapido", "/buscar-telefono") deben
# declararse ANTES de "/{cliente_id}" — si no, FastAPI intenta parsear el
# segmento como UUID y responde 422 en vez de llegar a estos endpoints.

@router.get("/buscar-telefono", response_model=ResponseEnvelope[ClienteResponse])
async def buscar_cliente_por_telefono(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    telefono: Annotated[str, Query(description="Número de WhatsApp/celular exacto")],
) -> ResponseEnvelope[ClienteResponse]:
    """
    WHY: Fase 2 (agente WhatsApp) — n8n usa esto para saber si quien escribe
         ya es cliente antes de agendar una cita. data=null si no existe
         (no es un error, es una respuesta válida para este flujo).
    """
    cliente = await ClienteService.buscar_por_telefono(db, telefono)
    return ResponseEnvelope(data=ClienteResponse.model_validate(cliente) if cliente else None)


@router.get("/verificar-existente", response_model=ResponseEnvelope[ClienteResponse])
async def verificar_cliente_existente(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    tipo_identificacion_id: Annotated[uuid.UUID, Query()],
    numero_identificacion: Annotated[str, Query()],
) -> ResponseEnvelope[ClienteResponse]:
    """
    WHY: el frontend consulta esto apenas se completa el número de
         identificación (antes de llenar el resto del formulario) para
         preguntarle al usuario si quiere cargar los datos de un cliente
         que ya existe con esa identificación — data=null si no existe
         (respuesta válida, no un error).
    """
    cliente = await ClienteService.get_by_identificacion(db, tipo_identificacion_id, numero_identificacion)
    return ResponseEnvelope(data=ClienteResponse.model_validate(cliente) if cliente else None)


@router.post(
    "/registro-rapido",
    response_model=ResponseEnvelope[ClienteResponse],
    status_code=status.HTTP_201_CREATED,
)
async def registro_rapido_cliente(
    data: ClienteRegistroRapido,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ClienteResponse]:
    """
    WHY: Fase 2 (agente WhatsApp) — registro mínimo (nombre + celular) para
         un cliente nuevo que agenda cita sin estar registrado. El resto de
         datos queda pendiente (datos_completos=False) para que el asesor
         los complete en recepción.
    """
    try:
        cliente = await ClienteService.crear_cliente_rapido(db, data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=ClienteResponse.model_validate(cliente))


@router.get("/{cliente_id}", response_model=ResponseEnvelope[ClienteResponse])
async def get_cliente(
    cliente_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[ClienteResponse]:
    """Obtener cliente por ID."""
    cliente = await ClienteService.get_by_id(db, cliente_id)
    if not cliente:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cliente no encontrado")
    return ResponseEnvelope(data=ClienteResponse.model_validate(cliente))


@router.put("/{cliente_id}", response_model=ResponseEnvelope[ClienteResponse])
async def update_cliente(
    cliente_id: uuid.UUID,
    cliente_data: ClienteUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[ClienteResponse]:
    """Actualizar cliente (CL024) conservando el mismo identificador."""
    try:
        cliente = await ClienteService.update_cliente(db, cliente_id, cliente_data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if not cliente:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cliente no encontrado")
    return ResponseEnvelope(data=ClienteResponse.model_validate(cliente))


@router.delete("/{cliente_id}", response_model=ResponseEnvelope[dict])
async def delete_cliente(
    cliente_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[dict]:
    """WHY: Soft delete de cliente. Solo administradores."""
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden eliminar clientes"
        )

    try:
        success = await ClienteService.delete_cliente(db, cliente_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cliente no encontrado")
    return ResponseEnvelope(data={"message": "Cliente eliminado exitosamente"})


@router.post("/{cliente_id}/reactivate", response_model=ResponseEnvelope[dict])
async def reactivate_cliente(
    cliente_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[dict]:
    """Reactivar cliente eliminado (soft delete). Solo administradores."""
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden reactivar clientes"
        )

    success = await ClienteService.reactivate_cliente(db, cliente_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cliente no encontrado o ya está activo"
        )
    return ResponseEnvelope(data={"message": "Cliente reactivado exitosamente"})
