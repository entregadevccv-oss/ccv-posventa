"""
src/api/ordenes_trabajo.py

WHY: Endpoints REST para gestion de ordenes de trabajo del taller.
     CRUD completo con estados, servicios, productos y autorizacion del cliente.

Responsabilidad unica: endpoints HTTP de ordenes de trabajo.
NO hace: logica de negocio (usa services/), validaciones (usa schemas/).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.common import PaginatedResponse, PaginationMeta, PaginationParams, ResponseEnvelope
from src.schemas.ordenes_trabajo import (
    OrdenCambioEstado,
    OrdenCreate,
    OrdenListItem,
    OrdenProductoAdd,
    OrdenResponse,
    OrdenServicioAdd,
    OrdenUpdate,
)
from src.services.ordenes_trabajo import OrdenTrabajoService

router = APIRouter()


def _orden_to_response(orden) -> OrdenResponse:
    """
    WHY: Funcion auxiliar para convertir modelo ORM a schema de respuesta.
         Centraliza la logica de mapeo incluyendo relaciones de detalle.
    """
    from src.schemas.ordenes_trabajo import OrdenProductoItem, OrdenServicioItem

    servicios_items = [
        OrdenServicioItem(
            id=s.id,
            servicio_id=s.servicio_id,
            nombre=s.servicio.nombre,
            cantidad=s.cantidad,
            precio_unitario=s.precio_unitario,
            descuento_porcentaje=s.descuento_porcentaje,
            tiempo_estimado=s.tiempo_estimado,
            tiempo_real=s.tiempo_real,
            estado=s.estado,
        )
        for s in (orden.servicios or [])
    ]

    productos_items = [
        OrdenProductoItem(
            id=p.id,
            producto_id=p.producto_id,
            descripcion=p.producto.descripcion,
            cantidad=p.cantidad,
            precio_unitario=p.precio_unitario,
            costo_unitario=p.costo_unitario,
            descuento_porcentaje=p.descuento_porcentaje,
            reservado=p.reservado,
            despachado=p.despachado,
        )
        for p in (orden.productos or [])
    ]

    return OrdenResponse(
        id=orden.id,
        numero_orden=orden.numero_orden,
        cliente_id=orden.cliente_id,
        vehiculo_id=orden.vehiculo_id,
        tecnico_id=orden.tecnico_id,
        cita_id=orden.cita_id,
        asesor_posventa_id=orden.asesor_posventa_id,
        estado=orden.estado,
        fecha_inicio=orden.fecha_inicio,
        fecha_completada=orden.fecha_completada,
        fecha_entrega=orden.fecha_entrega,
        kilometraje_ingreso=orden.kilometraje_ingreso,
        kilometraje_salida=orden.kilometraje_salida,
        motivo_excepcion_km=orden.motivo_excepcion_km,
        fecha_vencimiento_soat=orden.fecha_vencimiento_soat,
        fecha_vencimiento_tecnomecanica=orden.fecha_vencimiento_tecnomecanica,
        fecha_matricula=orden.fecha_matricula,
        tipo_ingreso=orden.tipo_ingreso,
        subtipo_mantenimiento=orden.subtipo_mantenimiento,
        aseguradora_id=orden.aseguradora_id,
        perito_id=orden.perito_id,
        presupuesto_consolidado=orden.presupuesto_consolidado,
        motivo_ingreso=orden.motivo_ingreso,
        diagnostico_inicial=orden.diagnostico_inicial,
        diagnostico_final=orden.diagnostico_final,
        requiere_autorizacion=orden.requiere_autorizacion,
        autorizada_cliente=orden.autorizada_cliente,
        fecha_autorizacion=orden.fecha_autorizacion,
        total_mano_obra=orden.total_mano_obra,
        total_repuestos=orden.total_repuestos,
        total_impuestos=orden.total_impuestos,
        total_descuentos=orden.total_descuentos,
        total_general=orden.total_general,
        observaciones_tecnico=orden.observaciones_tecnico,
        recomendaciones=orden.recomendaciones,
        observaciones_entrega=orden.observaciones_entrega,
        revision_calidad=orden.revision_calidad,
        revisado_por=orden.revisado_por,
        garantia_dias=orden.garantia_dias,
        garantia_km=orden.garantia_km,
        created_at=orden.created_at,
        updated_at=orden.updated_at,
        servicios=servicios_items,
        productos=productos_items,
    )


@router.get("/", response_model=PaginatedResponse[OrdenListItem])
async def list_ordenes(
    pagination: Annotated[PaginationParams, Depends()],
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    estado: Annotated[str | None, Query(description="Filtrar por estado")] = None,
    cliente_id: Annotated[uuid.UUID | None, Query(description="Filtrar por cliente")] = None,
    tecnico_id: Annotated[uuid.UUID | None, Query(description="Filtrar por tecnico")] = None,
    vehiculo_id: Annotated[uuid.UUID | None, Query(description="Filtrar por vehiculo (hoja de vida)")] = None,
    q: Annotated[str | None, Query(description="Busqueda rapida por numero de orden, placa o cliente")] = None,
) -> PaginatedResponse[OrdenListItem]:
    """
    WHY: Listar ordenes de trabajo con filtros opcionales.
         Usa OrdenListItem (resumido) para performance en listados grandes.
    """
    ordenes, total = await OrdenTrabajoService.list_ordenes(
        db, pagination,
        estado=estado, cliente_id=cliente_id, tecnico_id=tecnico_id, vehiculo_id=vehiculo_id, q=q,
    )

    items = [
        OrdenListItem(
            id=o.id,
            numero_orden=o.numero_orden,
            cliente_id=o.cliente_id,
            vehiculo_id=o.vehiculo_id,
            estado=o.estado,
            total_general=o.total_general,
            created_at=o.created_at,
            vehiculo_placa=o.vehiculo.patente,
            cliente_nombre=o.cliente.razon_social,
        )
        for o in ordenes
    ]

    total_pages = (total + pagination.per_page - 1) // pagination.per_page
    meta = PaginationMeta(
        page=pagination.page,
        per_page=pagination.per_page,
        total=total,
        total_pages=total_pages,
    )
    return PaginatedResponse(data=items, meta=meta)


@router.get("/activas", response_model=ResponseEnvelope[list[OrdenListItem]])
async def get_ordenes_activas(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[list[OrdenListItem]]:
    """
    WHY: Vista rapida de ordenes activas para el panel principal del taller.
         Muestra solo ordenes que requieren atencion inmediata.
    """
    ordenes = await OrdenTrabajoService.get_ordenes_activas(db)
    items = [
        OrdenListItem(
            id=o.id,
            numero_orden=o.numero_orden,
            cliente_id=o.cliente_id,
            vehiculo_id=o.vehiculo_id,
            estado=o.estado,
            total_general=o.total_general,
            created_at=o.created_at,
            vehiculo_placa=o.vehiculo.patente,
            cliente_nombre=o.cliente.razon_social,
        )
        for o in ordenes
    ]
    return ResponseEnvelope(data=items)


@router.get("/numero/{numero_orden}", response_model=ResponseEnvelope[OrdenResponse])
async def get_orden_by_numero(
    numero_orden: str,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[OrdenResponse]:
    """
    WHY: Buscar orden por numero es el caso de uso mas frecuente en el taller.
         El personal conoce el numero de orden mas que el UUID interno.
    """
    orden = await OrdenTrabajoService.get_by_numero(db, numero_orden)
    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Orden de trabajo '{numero_orden}' no encontrada",
        )
    return ResponseEnvelope(data=_orden_to_response(orden))


@router.get("/{orden_id}", response_model=ResponseEnvelope[OrdenResponse])
async def get_orden(
    orden_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[OrdenResponse]:
    """Obtener orden de trabajo por ID con informacion completa."""
    orden = await OrdenTrabajoService.get_by_id(db, orden_id)
    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Orden de trabajo no encontrada",
        )
    return ResponseEnvelope(data=_orden_to_response(orden))


@router.post("/", response_model=ResponseEnvelope[OrdenResponse], status_code=status.HTTP_201_CREATED)
async def create_orden(
    orden_data: OrdenCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[OrdenResponse]:
    """
    WHY: Crear nueva orden de trabajo con numero secuencial automatico.
         Valida que cliente y vehiculo existan y que el vehiculo pertenezca al cliente.
    """
    try:
        orden = await OrdenTrabajoService.create_orden(db, orden_data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    orden_completa = await OrdenTrabajoService.get_by_id(db, orden.id)
    return ResponseEnvelope(data=_orden_to_response(orden_completa))


@router.put("/{orden_id}", response_model=ResponseEnvelope[OrdenResponse])
async def update_orden(
    orden_id: uuid.UUID,
    orden_data: OrdenUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[OrdenResponse]:
    """Actualizar datos generales de una orden de trabajo."""
    orden = await OrdenTrabajoService.update_orden(db, orden_id, orden_data)
    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Orden de trabajo no encontrada",
        )
    return ResponseEnvelope(data=_orden_to_response(orden))


@router.post("/{orden_id}/estado", response_model=ResponseEnvelope[OrdenResponse])
async def cambiar_estado_orden(
    orden_id: uuid.UUID,
    estado_data: OrdenCambioEstado,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[OrdenResponse]:
    """
    WHY: Cambiar el estado de la orden siguiendo la maquina de estados.
         Solo permite transiciones validas para mantener integridad del flujo.
    """
    try:
        orden = await OrdenTrabajoService.cambiar_estado(
            db, orden_id,
            nuevo_estado=estado_data.nuevo_estado,
            observaciones=estado_data.observaciones,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Orden de trabajo no encontrada",
        )
    return ResponseEnvelope(data=_orden_to_response(orden))


@router.post("/{orden_id}/servicios", response_model=ResponseEnvelope[OrdenResponse])
async def agregar_servicio(
    orden_id: uuid.UUID,
    servicio_data: OrdenServicioAdd,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[OrdenResponse]:
    """
    WHY: Agregar un servicio de mano de obra a la orden.
         Recalcula automaticamente el total de mano de obra.
    """
    try:
        orden = await OrdenTrabajoService.agregar_servicio(db, orden_id, servicio_data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Orden de trabajo no encontrada",
        )
    return ResponseEnvelope(data=_orden_to_response(orden))


@router.post("/{orden_id}/productos", response_model=ResponseEnvelope[OrdenResponse])
async def agregar_producto(
    orden_id: uuid.UUID,
    producto_data: OrdenProductoAdd,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[OrdenResponse]:
    """
    WHY: Agregar un repuesto o producto a la orden.
         Descuenta stock automaticamente y recalcula totales.
    """
    try:
        orden = await OrdenTrabajoService.agregar_producto(db, orden_id, producto_data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Orden de trabajo no encontrada",
        )
    return ResponseEnvelope(data=_orden_to_response(orden))


@router.delete("/{orden_id}/productos/{orden_producto_id}", response_model=ResponseEnvelope[OrdenResponse])
async def quitar_producto(
    orden_id: uuid.UUID,
    orden_producto_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[OrdenResponse]:
    """
    WHY: Quitar un repuesto del presupuesto — aplica igual si se agregó
         manualmente o vino de un paquete de servicio. Libera stock
         reservado y recalcula totales.
    """
    try:
        orden = await OrdenTrabajoService.quitar_producto(db, orden_id, orden_producto_id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Orden de trabajo no encontrada",
        )
    return ResponseEnvelope(data=_orden_to_response(orden))


@router.post("/{orden_id}/autorizar", response_model=ResponseEnvelope[OrdenResponse])
async def autorizar_orden(
    orden_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[OrdenResponse]:
    """
    WHY: Registrar autorizacion del cliente para proceder con el trabajo.
         Si la orden estaba pendiente de autorizacion, la retorna a en_proceso.
    """
    orden = await OrdenTrabajoService.autorizar_orden(db, orden_id)
    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Orden de trabajo no encontrada",
        )
    return ResponseEnvelope(data=_orden_to_response(orden))


@router.put("/{orden_id}/presupuesto-consolidado", response_model=ResponseEnvelope[OrdenResponse])
async def consolidar_presupuesto(
    orden_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[OrdenResponse]:
    """
    WHY: M3 — marca el presupuesto (mano de obra + repuestos) como listo para
         presentar al cliente. No transiciona estado (la orden sigue en
         en_diagnostico hasta que el tecnico finalice el diagnostico).
    """
    try:
        orden = await OrdenTrabajoService.consolidar_presupuesto(db, orden_id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Orden de trabajo no encontrada",
        )
    return ResponseEnvelope(data=_orden_to_response(orden))


@router.delete("/{orden_id}", response_model=ResponseEnvelope[dict])
async def delete_orden(
    orden_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[dict]:
    """Soft delete de orden de trabajo. Solo administradores."""
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden eliminar órdenes"
        )
    success = await OrdenTrabajoService.delete_orden(db, orden_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Orden de trabajo no encontrada"
        )
    return ResponseEnvelope(data={"message": "Orden de trabajo eliminada exitosamente"})
