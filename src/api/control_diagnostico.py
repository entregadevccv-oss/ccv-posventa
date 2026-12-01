"""
src/api/control_diagnostico.py

WHY: Endpoints REST del Control del Diagnóstico — SLA (Fase 5.4 CTI v2,
     RN-CDG). Anidados bajo /ordenes, igual que diagnostico.py.

Responsabilidad única: endpoints HTTP. NO hace: lógica de negocio (ver
services/control_diagnostico.py).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.models.control_diagnostico import ControlDiagnosticoSLA
from src.schemas.common import ResponseEnvelope
from src.schemas.control_diagnostico import (
    AutorizarProrrogaRequest,
    ConfirmarDiagnosticoRequest,
    ControlDiagnosticoResponse,
    ProrrogaResponse,
    ReasignacionTecnicoResponse,
    ReasignarTecnicoRequest,
)
from src.services.control_diagnostico import ControlDiagnosticoService

router = APIRouter()


def _a_response(control: ControlDiagnosticoSLA) -> ControlDiagnosticoResponse:
    calculado = ControlDiagnosticoService.calcular_estado(control)
    return ControlDiagnosticoResponse(
        id=control.id, orden_id=control.orden_id, fecha_inicio=control.fecha_inicio,
        fecha_limite=calculado["fecha_limite"], prorrogas_autorizadas=control.prorrogas_autorizadas,
        prorrogas_disponibles=calculado["prorrogas_disponibles"], vencido=calculado["vencido"],
        minutos_restantes=calculado["minutos_restantes"], confirmado=control.confirmado,
        fecha_confirmacion=control.fecha_confirmacion, confirmado_por_id=control.confirmado_por_id,
        prorrogas=[ProrrogaResponse.model_validate(p) for p in control.prorrogas],
    )


@router.get("/{orden_id}/control-diagnostico", response_model=ResponseEnvelope[ControlDiagnosticoResponse])
async def get_control_diagnostico(
    orden_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ControlDiagnosticoResponse]:
    control = await ControlDiagnosticoService.get_por_orden(db, orden_id)
    if not control:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Esta orden no tiene control de diagnóstico")
    return ResponseEnvelope(data=_a_response(control))


@router.post("/{orden_id}/control-diagnostico/prorroga", response_model=ResponseEnvelope[ControlDiagnosticoResponse])
async def autorizar_prorroga(
    orden_id: uuid.UUID,
    data: AutorizarProrrogaRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ControlDiagnosticoResponse]:
    """RN-CDG-004/005: máximo 2 prórrogas de 15 minutos, autorizadas por el Jefe de Taller."""
    try:
        control = await ControlDiagnosticoService.autorizar_prorroga(db, orden_id, data.jefe_taller_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=_a_response(control))


@router.post("/{orden_id}/control-diagnostico/confirmar", response_model=ResponseEnvelope[ControlDiagnosticoResponse])
async def confirmar_diagnostico(
    orden_id: uuid.UUID,
    data: ConfirmarDiagnosticoRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ControlDiagnosticoResponse]:
    """RN-CDG-009/016: detiene el control y habilita agregar conceptos al presupuesto."""
    try:
        control = await ControlDiagnosticoService.confirmar_finalizacion(db, orden_id, data.jefe_taller_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=_a_response(control))


@router.put(
    "/{orden_id}/control-diagnostico/reasignar-tecnico",
    response_model=ResponseEnvelope[ReasignacionTecnicoResponse],
)
async def reasignar_tecnico(
    orden_id: uuid.UUID,
    data: ReasignarTecnicoRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ReasignacionTecnicoResponse]:
    """RN-CDG-014/015: reasignar técnico mientras el diagnóstico está en curso (no confirmado)."""
    try:
        await ControlDiagnosticoService.reasignar_tecnico(db, orden_id, data.tecnico_id, data.motivo)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    reasignaciones = await ControlDiagnosticoService.listar_reasignaciones(db, orden_id)
    return ResponseEnvelope(data=ReasignacionTecnicoResponse.model_validate(reasignaciones[-1]))


@router.get(
    "/{orden_id}/control-diagnostico/reasignaciones",
    response_model=ResponseEnvelope[list[ReasignacionTecnicoResponse]],
)
async def listar_reasignaciones(
    orden_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[list[ReasignacionTecnicoResponse]]:
    reasignaciones = await ControlDiagnosticoService.listar_reasignaciones(db, orden_id)
    return ResponseEnvelope(data=[ReasignacionTecnicoResponse.model_validate(r) for r in reasignaciones])
