"""
src/api/paquetes.py

WHY: Endpoints REST del módulo Paquetes de Servicio
     (docs/INSTRUCCION_MODULO_PAQUETES_SERVICIO.md, §9.4). Cuatro routers
     separados —paquetes, catálogo, modelos de vehículo y configuración
     global— montados bajo prefijos distintos en api/router.py.

Responsabilidad única: endpoints HTTP. NO hace: lógica de negocio (usa
services/paquetes.py) ni cálculo de precios (usa services/motor_precios.py
a través de PaqueteServicioService.calcular_totales).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.common import PaginatedResponse, PaginationMeta, PaginationParams, ResponseEnvelope
from src.schemas.paquetes import (
    AplicarPaqueteResponse,
    CatalogoItemResponse,
    CatalogoItemVincularProducto,
    ConfiguracionPreciosResponse,
    ConfiguracionPreciosUpdate,
    LineaCalculadaResponse,
    ModelosAplicablesSet,
    PaqueteAplicadoItemUpdate,
    PaqueteAplicadoResponse,
    PaqueteCalculadoResponse,
    PaqueteComponenteAdd,
    PaqueteComponenteResponse,
    PaqueteComponenteUpdate,
    PaqueteServicioClonar,
    PaqueteServicioCreate,
    PaqueteServicioListItem,
    PaqueteServicioResponse,
    PaqueteServicioUpdate,
    VehiculoModeloCreate,
    VehiculoModeloResponse,
)
from src.services.paquetes import (
    CatalogoItemService,
    ConfiguracionPreciosService,
    PaqueteAplicadoService,
    PaqueteServicioService,
    VehiculoModeloService,
)

router = APIRouter()
catalogo_router = APIRouter()
modelos_router = APIRouter()
config_router = APIRouter()
# WHY: aplicar un paquete muta una orden de trabajo — router aparte montado
#      bajo el prefijo /ordenes (api/router.py), mismo patron que
#      diagnostico_router/cotizacion_router, para no mezclar dueños de URL.
aplicar_router = APIRouter()


def _requiere_admin(current_user: dict) -> None:
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden realizar esta acción",
        )


# ── Catálogo unificado ───────────────────────────────────────────────────────

@catalogo_router.get("", response_model=ResponseEnvelope[list[CatalogoItemResponse]])
async def buscar_catalogo(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    q: Annotated[str | None, Query(description="Buscar por descripción o código")] = None,
    tipo: Annotated[str | None, Query(description="repuesto | mano_de_obra | consumible")] = None,
    solo_validos: Annotated[bool, Query(description="Excluir ítems con precio_invalido")] = True,
) -> ResponseEnvelope[list[CatalogoItemResponse]]:
    """Explorador de catálogo (§6) — buscador con filtro de tipo, ítems inválidos señalados."""
    items = await CatalogoItemService.search(db, q=q, tipo=tipo, solo_validos=solo_validos)
    return ResponseEnvelope(data=[CatalogoItemResponse.model_validate(i) for i in items])


@catalogo_router.put("/{item_id}/vincular-producto", response_model=ResponseEnvelope[CatalogoItemResponse])
async def vincular_producto(
    item_id: uuid.UUID,
    data: CatalogoItemVincularProducto,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[CatalogoItemResponse]:
    """
    WHY: puente entre el catálogo de paquetes (CatalogoItem) y el
    inventario real (Producto, M3) — sin esto, "aplicar paquete a orden"
    no puede chequear ni reservar stock de sus repuestos/consumibles.
    """
    try:
        item = await CatalogoItemService.vincular_producto(db, item_id, data.producto_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=CatalogoItemResponse.model_validate(item))


# ── Modelos de vehículo (aplicabilidad) ─────────────────────────────────────

@modelos_router.get("", response_model=ResponseEnvelope[list[VehiculoModeloResponse]])
async def listar_modelos(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[list[VehiculoModeloResponse]]:
    modelos = await VehiculoModeloService.list_modelos(db)
    return ResponseEnvelope(data=[VehiculoModeloResponse.model_validate(m) for m in modelos])


@modelos_router.post(
    "", response_model=ResponseEnvelope[VehiculoModeloResponse], status_code=status.HTTP_201_CREATED
)
async def crear_modelo(
    data: VehiculoModeloCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[VehiculoModeloResponse]:
    modelo = await VehiculoModeloService.create(db, data)
    return ResponseEnvelope(data=VehiculoModeloResponse.model_validate(modelo))


# ── Configuración global de precios ─────────────────────────────────────────

@config_router.get("", response_model=ResponseEnvelope[ConfiguracionPreciosResponse])
async def obtener_configuracion(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ConfiguracionPreciosResponse]:
    config = await ConfiguracionPreciosService.get_or_create(db)
    return ResponseEnvelope(data=ConfiguracionPreciosResponse.model_validate(config))


@config_router.put("", response_model=ResponseEnvelope[ConfiguracionPreciosResponse])
async def actualizar_configuracion(
    data: ConfiguracionPreciosUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ConfiguracionPreciosResponse]:
    """
    WHY: cambiar tarifa/hora o IVA global recalcula en vivo TODOS los
         paquetes que las usan (§5.9) — mayor radio de impacto que crear un
         producto, por eso solo Admin (mismo patrón que POST /productos).
    """
    _requiere_admin(current_user)
    config = await ConfiguracionPreciosService.update(db, data)
    return ResponseEnvelope(data=ConfiguracionPreciosResponse.model_validate(config))


# ── Paquetes de servicio ──────────────────────────────────────────────────────

@router.get("", response_model=PaginatedResponse[PaqueteServicioListItem])
async def listar_paquetes(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends()] = PaginationParams(),
    estado: Annotated[str | None, Query(description="borrador | activo | archivado")] = None,
) -> PaginatedResponse[PaqueteServicioListItem]:
    paquetes, total = await PaqueteServicioService.list_paquetes(db, pagination, estado)
    total_pages = (total + pagination.per_page - 1) // pagination.per_page
    return PaginatedResponse(
        data=[PaqueteServicioListItem.model_validate(p) for p in paquetes],
        meta=PaginationMeta(
            page=pagination.page, per_page=pagination.per_page, total=total, total_pages=total_pages
        ),
    )


@router.post("", response_model=ResponseEnvelope[PaqueteServicioResponse], status_code=status.HTTP_201_CREATED)
async def crear_paquete(
    data: PaqueteServicioCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[PaqueteServicioResponse]:
    paquete = await PaqueteServicioService.create_paquete(db, data)
    paquete = await PaqueteServicioService.get_by_id(db, paquete.id)
    return ResponseEnvelope(data=PaqueteServicioResponse.model_validate(paquete))


@router.get("/{paquete_id}", response_model=ResponseEnvelope[PaqueteServicioResponse])
async def obtener_paquete(
    paquete_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[PaqueteServicioResponse]:
    paquete = await PaqueteServicioService.get_by_id(db, paquete_id)
    if not paquete:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paquete no encontrado")
    return ResponseEnvelope(data=PaqueteServicioResponse.model_validate(paquete))


@router.put("/{paquete_id}", response_model=ResponseEnvelope[PaqueteServicioResponse])
async def actualizar_paquete(
    paquete_id: uuid.UUID,
    data: PaqueteServicioUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[PaqueteServicioResponse]:
    paquete = await PaqueteServicioService.update_paquete(db, paquete_id, data)
    if not paquete:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paquete no encontrado")
    return ResponseEnvelope(data=PaqueteServicioResponse.model_validate(paquete))


@router.get("/{paquete_id}/totales", response_model=ResponseEnvelope[PaqueteCalculadoResponse])
async def calcular_totales(
    paquete_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    incluir_opcionales: Annotated[bool, Query()] = True,
) -> ResponseEnvelope[PaqueteCalculadoResponse]:
    """Panel de totales en vivo (§6) — recalcula con la configuración global actual."""
    paquete = await PaqueteServicioService.get_by_id(db, paquete_id)
    if not paquete:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paquete no encontrado")

    calculado = await PaqueteServicioService.calcular_totales(db, paquete_id, incluir_opcionales)
    componentes_incluidos = [
        c for c in paquete.componentes if c.obligatorio or incluir_opcionales
    ]
    lineas = [
        LineaCalculadaResponse(
            componente_id=comp.id,
            catalogo_item_id=comp.catalogo_item.id,
            tipo=comp.catalogo_item.tipo,
            descripcion=comp.catalogo_item.descripcion,
            codigo_proveedor=comp.catalogo_item.codigo_proveedor,
            cantidad=comp.cantidad,
            unidad=comp.catalogo_item.unidad,
            precio_unit=linea.precio_unit,
            aplica_iva=linea.aplica_iva,
            iva_linea=linea.iva_linea,
            total_linea=linea.total_linea,
            obligatorio=comp.obligatorio,
            producto_id=comp.catalogo_item.producto_id,
        )
        for comp, linea in zip(componentes_incluidos, calculado.lineas)
    ]
    return ResponseEnvelope(data=PaqueteCalculadoResponse(
        subtotal=calculado.subtotal,
        descuento=calculado.descuento,
        iva_total=calculado.iva_total,
        total=calculado.total,
        lineas=lineas,
    ))


@router.post("/{paquete_id}/componentes", response_model=ResponseEnvelope[PaqueteComponenteResponse], status_code=status.HTTP_201_CREATED)
async def agregar_componente(
    paquete_id: uuid.UUID,
    data: PaqueteComponenteAdd,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[PaqueteComponenteResponse]:
    try:
        componente = await PaqueteServicioService.agregar_componente(db, paquete_id, data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=PaqueteComponenteResponse.model_validate(componente))


@router.put("/componentes/{componente_id}", response_model=ResponseEnvelope[PaqueteComponenteResponse])
async def actualizar_componente(
    componente_id: uuid.UUID,
    data: PaqueteComponenteUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[PaqueteComponenteResponse]:
    componente = await PaqueteServicioService.actualizar_componente(db, componente_id, data)
    if not componente:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Componente no encontrado")
    return ResponseEnvelope(data=PaqueteComponenteResponse.model_validate(componente))


@router.delete("/componentes/{componente_id}", response_model=ResponseEnvelope[dict])
async def quitar_componente(
    componente_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[dict]:
    eliminado = await PaqueteServicioService.quitar_componente(db, componente_id)
    if not eliminado:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Componente no encontrado")
    return ResponseEnvelope(data={"message": "Componente eliminado"})


@router.put("/{paquete_id}/modelos-aplicables", response_model=ResponseEnvelope[PaqueteServicioResponse])
async def set_modelos_aplicables(
    paquete_id: uuid.UUID,
    data: ModelosAplicablesSet,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[PaqueteServicioResponse]:
    try:
        paquete = await PaqueteServicioService.set_modelos_aplicables(db, paquete_id, data.modelo_ids)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    if not paquete:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paquete no encontrado")
    return ResponseEnvelope(data=PaqueteServicioResponse.model_validate(paquete))


@router.post("/{paquete_id}/ajustar-modelo/{vehiculo_modelo_id}", response_model=ResponseEnvelope[PaqueteServicioResponse])
async def ajustar_a_modelo(
    paquete_id: uuid.UUID,
    vehiculo_modelo_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[PaqueteServicioResponse]:
    """Escenario BDD §8 'Cambiar litros de aceite por modelo' — fija aplicabilidad y ajusta consumibles."""
    try:
        paquete = await PaqueteServicioService.ajustar_a_modelo(db, paquete_id, vehiculo_modelo_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    if not paquete:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paquete no encontrado")
    return ResponseEnvelope(data=PaqueteServicioResponse.model_validate(paquete))


@router.post("/{paquete_id}/clonar", response_model=ResponseEnvelope[PaqueteServicioResponse], status_code=status.HTTP_201_CREATED)
async def clonar_paquete(
    paquete_id: uuid.UUID,
    data: PaqueteServicioClonar,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[PaqueteServicioResponse]:
    clon = await PaqueteServicioService.clonar_paquete(db, paquete_id, data.nuevo_nombre)
    if not clon:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paquete no encontrado")
    return ResponseEnvelope(data=PaqueteServicioResponse.model_validate(clon))


@router.post("/{paquete_id}/activar", response_model=ResponseEnvelope[PaqueteServicioResponse])
async def activar_paquete(
    paquete_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[PaqueteServicioResponse]:
    try:
        paquete = await PaqueteServicioService.activar_paquete(db, paquete_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    if not paquete:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paquete no encontrado")
    return ResponseEnvelope(data=PaqueteServicioResponse.model_validate(paquete))


@router.post("/{paquete_id}/archivar", response_model=ResponseEnvelope[PaqueteServicioResponse])
async def archivar_paquete(
    paquete_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[PaqueteServicioResponse]:
    paquete = await PaqueteServicioService.archivar_paquete(db, paquete_id)
    if not paquete:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paquete no encontrado")
    return ResponseEnvelope(data=PaqueteServicioResponse.model_validate(paquete))


@router.delete("/{paquete_id}", response_model=ResponseEnvelope[dict])
async def eliminar_paquete(
    paquete_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[dict]:
    """Soft delete de paquete de servicio. Solo administradores (mismo patrón que /productos)."""
    _requiere_admin(current_user)
    eliminado = await PaqueteServicioService.delete_paquete(db, paquete_id)
    if not eliminado:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paquete no encontrado")
    return ResponseEnvelope(data={"message": "Paquete eliminado"})


# ── Aplicar paquete a una orden de trabajo ──────────────────────────────────

@aplicar_router.post(
    "/{orden_id}/paquetes/{paquete_id}/aplicar",
    response_model=ResponseEnvelope[AplicarPaqueteResponse],
)
async def aplicar_paquete_a_orden(
    orden_id: uuid.UUID,
    paquete_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[AplicarPaqueteResponse]:
    """
    WHY: trae de una vez la mano de obra + repuestos de un paquete a la
    orden, en vez de agregarlos uno por uno. No es todo o nada — cada
    línea de mano de obra se agrega siempre; cada repuesto/consumible
    requiere estar vinculado a un Producto real y con stock suficiente,
    si no queda como alerta en la respuesta.
    """
    try:
        resultado = await PaqueteServicioService.aplicar_a_orden(db, paquete_id, orden_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=resultado)


# ── Paquetes aplicados (checklist de ejecución — Documento 7) ──────────────

@aplicar_router.get(
    "/{orden_id}/paquetes-aplicados",
    response_model=ResponseEnvelope[list[PaqueteAplicadoResponse]],
    summary="Listar los paquetes aplicados a una orden, con su checklist de ejecución",
)
async def listar_paquetes_aplicados(
    orden_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[list[PaqueteAplicadoResponse]]:
    aplicados = await PaqueteAplicadoService.list_por_orden(db, orden_id)
    return ResponseEnvelope(data=[PaqueteAplicadoResponse.model_validate(a) for a in aplicados])


@aplicar_router.patch(
    "/{orden_id}/paquetes-aplicados/{paquete_aplicado_id}/items/{item_id}",
    response_model=ResponseEnvelope[PaqueteAplicadoResponse],
    summary="Marcar (o desmarcar) un ítem del checklist de ejecución como completado",
)
async def marcar_item_completado(
    orden_id: uuid.UUID,
    paquete_aplicado_id: uuid.UUID,
    item_id: uuid.UUID,
    data: PaqueteAplicadoItemUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[PaqueteAplicadoResponse]:
    try:
        await PaqueteAplicadoService.marcar_item(db, paquete_aplicado_id, item_id, data.completado)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    aplicado = await PaqueteAplicadoService.get_by_id(db, paquete_aplicado_id)
    return ResponseEnvelope(data=PaqueteAplicadoResponse.model_validate(aplicado))
