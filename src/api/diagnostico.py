"""
src/api/diagnostico.py

WHY: Endpoints del Módulo 2 — Diagnóstico Físico y Costeo de Taller.
     Expone asignación de técnico, consulta del tempario y mano de obra
     cotizada, vinculadas a la Llave ID (OrdenTrabajo).

Responsabilidad única: endpoints HTTP de diagnóstico y costeo.
NO hace: lógica de negocio (usa services/diagnostico.py).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.common import ResponseEnvelope
from src.schemas.diagnostico import (
    AsignacionTecnicoRequest,
    CatalogoTemparioResponse,
    InspeccionRequest,
    ManoObraCotizadaCreate,
    ManoObraCotizadaResponse,
    OrdenAsignacionResponse,
    PruebaRutaFinalizar,
    PruebaRutaIniciar,
    PruebaRutaResponse,
)
from src.services.diagnostico import DiagnosticoService

# WHY: dos routers separados — uno anidado bajo /ordenes (accion sobre una
#      Llave ID puntual) y otro para el catalogo maestro /tempario.
router = APIRouter()
tempario_router = APIRouter()


# ── Inspección (Jefe Taller) / Asignación de Técnico ────────────────────────

@router.post(
    "/{orden_id}/inspeccionar",
    response_model=ResponseEnvelope[OrdenAsignacionResponse],
    summary="Inspeccionar la Llave ID (decide si requiere prueba de ruta)",
)
async def inspeccionar(
    orden_id: uuid.UUID,
    data: InspeccionRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[OrdenAsignacionResponse]:
    """
    Inspección (Fase 5.1 CTI, RN-INS-001 a 011): el jefe de taller revisa la
    orden en 'abierta' y decide si requiere prueba de ruta. La orden
    permanece 'abierta' — asignar técnico es un paso posterior (ver
    PUT /{orden_id}/asignar), separado desde la auditoría CTI v2.
    """
    try:
        orden = await DiagnosticoService.inspeccionar(db, orden_id, data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Orden {orden_id} no encontrada"
        )
    return ResponseEnvelope(data=OrdenAsignacionResponse.model_validate(orden))


@router.put(
    "/{orden_id}/asignar",
    response_model=ResponseEnvelope[OrdenAsignacionResponse],
    summary="Asignar técnico responsable a la Llave ID",
)
async def asignar_tecnico(
    orden_id: uuid.UUID,
    data: AsignacionTecnicoRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[OrdenAsignacionResponse]:
    """
    Asignación de Técnico Responsable (Fase 5.3 CTI, RN-AST-001 a 011).
    Requiere que la orden ya haya sido inspeccionada y, si se marcó que
    requiere prueba de ruta, que ya exista una finalizada. Al confirmar,
    la orden transiciona a 'en_diagnostico' (RN-AST-008).
    """
    try:
        orden = await DiagnosticoService.asignar_tecnico(db, orden_id, data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Orden {orden_id} no encontrada"
        )
    return ResponseEnvelope(data=OrdenAsignacionResponse.model_validate(orden))


# ── Mano de Obra Cotizada ───────────────────────────────────────────────────

@router.post(
    "/{orden_id}/mano-obra",
    response_model=ResponseEnvelope[ManoObraCotizadaResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Costear mano de obra de la Llave ID",
)
async def agregar_mano_obra(
    orden_id: uuid.UUID,
    data: ManoObraCotizadaCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ManoObraCotizadaResponse]:
    """
    El jefe de taller registra mano de obra costeada, opcionalmente basada
    en una operación del tempario, con valor final editable a su criterio.
    """
    orden = await DiagnosticoService.get_orden_activa(db, orden_id)
    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Orden {orden_id} no encontrada"
        )

    try:
        mano_obra = await DiagnosticoService.agregar_mano_obra(db, orden_id, data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    return ResponseEnvelope(data=ManoObraCotizadaResponse.model_validate(mano_obra))


@router.get(
    "/{orden_id}/mano-obra",
    response_model=ResponseEnvelope[list[ManoObraCotizadaResponse]],
    summary="Listar mano de obra cotizada de la Llave ID",
)
async def listar_mano_obra(
    orden_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[list[ManoObraCotizadaResponse]]:
    """Lista toda la mano de obra cotizada registrada para una orden."""
    orden = await DiagnosticoService.get_orden_activa(db, orden_id)
    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Orden {orden_id} no encontrada"
        )

    items = await DiagnosticoService.listar_mano_obra(db, orden_id)
    return ResponseEnvelope(
        data=[ManoObraCotizadaResponse.model_validate(m) for m in items]
    )


# ── Prueba de Ruta Inicial (Documento 5) ─────────────────────────────────────

@router.post(
    "/{orden_id}/pruebas-ruta/iniciar",
    response_model=ResponseEnvelope[PruebaRutaResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Iniciar una prueba de ruta de la Llave ID",
)
async def iniciar_prueba_ruta(
    orden_id: uuid.UUID,
    data: PruebaRutaIniciar,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[PruebaRutaResponse]:
    """Registra el inicio de una prueba de ruta (RN-PRI-001). Datos de cierre se agregan al finalizar."""
    try:
        prueba = await DiagnosticoService.iniciar_prueba_ruta(db, orden_id, data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=PruebaRutaResponse.model_validate(prueba))


@router.patch(
    "/{orden_id}/pruebas-ruta/{prueba_id}/finalizar",
    response_model=ResponseEnvelope[PruebaRutaResponse],
    summary="Finalizar una prueba de ruta (queda inmutable)",
)
async def finalizar_prueba_ruta(
    orden_id: uuid.UUID,
    prueba_id: uuid.UUID,
    data: PruebaRutaFinalizar,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[PruebaRutaResponse]:
    """Cierra la prueba de ruta (RN-PRI-002/006/009) — no puede editarse después."""
    try:
        prueba = await DiagnosticoService.finalizar_prueba_ruta(db, orden_id, prueba_id, data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=PruebaRutaResponse.model_validate(prueba))


@router.get(
    "/{orden_id}/pruebas-ruta",
    response_model=ResponseEnvelope[list[PruebaRutaResponse]],
    summary="Listar pruebas de ruta de la Llave ID",
)
async def listar_pruebas_ruta(
    orden_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[list[PruebaRutaResponse]]:
    """Lista todas las pruebas de ruta registradas para una orden."""
    orden = await DiagnosticoService.get_orden_activa(db, orden_id)
    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Orden {orden_id} no encontrada"
        )

    items = await DiagnosticoService.listar_pruebas_ruta(db, orden_id)
    return ResponseEnvelope(
        data=[PruebaRutaResponse.model_validate(p) for p in items]
    )


# ── Catálogo de Tempario ────────────────────────────────────────────────────

@tempario_router.get(
    "",
    response_model=ResponseEnvelope[list[CatalogoTemparioResponse]],
    summary="Consultar catálogo maestro de tempario",
)
async def listar_tempario(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[list[CatalogoTemparioResponse]]:
    """Consulta el catálogo maestro de operaciones de mano de obra (Tempario)."""
    operaciones = await DiagnosticoService.listar_tempario(db)
    return ResponseEnvelope(
        data=[CatalogoTemparioResponse.model_validate(o) for o in operaciones]
    )
