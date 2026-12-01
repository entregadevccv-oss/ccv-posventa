"""
src/api/planificacion.py

WHY: Endpoints de asignación de ejecutor por línea (Fase 9 CTI v2, RN-PLA).
     Anidados bajo /ordenes, igual que diagnostico.py y cotizacion.py.

Responsabilidad única: endpoints HTTP de asignación de ejecutor.
NO hace: lógica de negocio (ver services/planificacion.py).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.common import ResponseEnvelope
from src.schemas.diagnostico import ManoObraCotizadaResponse
from src.schemas.ordenes_trabajo import OrdenServicioItem
from src.schemas.planificacion import AsignarEjecutorRequest
from src.services.planificacion import PlanificacionService

router = APIRouter()


@router.post(
    "/{orden_id}/planificacion/mano-obra/{mano_obra_id}/ejecutor",
    response_model=ResponseEnvelope[ManoObraCotizadaResponse],
    summary="Asignar ejecutor a una línea de mano de obra aprobada",
)
async def asignar_ejecutor_mano_obra(
    orden_id: uuid.UUID,
    mano_obra_id: uuid.UUID,
    data: AsignarEjecutorRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ManoObraCotizadaResponse]:
    """
    RN-PLA-007/008/009: el sistema propone como ejecutor al técnico que hizo
    el diagnóstico (orden.tecnico_id, ver frontend) pero el asesor puede
    confirmarlo o asignar otro — este endpoint aplica la asignación final.
    """
    try:
        mano_obra = await PlanificacionService.asignar_ejecutor_mano_obra(
            db, orden_id, mano_obra_id, data.ejecutor_id
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=ManoObraCotizadaResponse.model_validate(mano_obra))


@router.post(
    "/{orden_id}/planificacion/servicios/{servicio_id}/ejecutor",
    response_model=ResponseEnvelope[OrdenServicioItem],
    summary="Asignar ejecutor a una línea de servicio aprobada",
)
async def asignar_ejecutor_servicio(
    orden_id: uuid.UUID,
    servicio_id: uuid.UUID,
    data: AsignarEjecutorRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[OrdenServicioItem]:
    """RN-PLA-007/008/009: mismo criterio que asignar_ejecutor_mano_obra, para servicios."""
    try:
        servicio = await PlanificacionService.asignar_ejecutor_servicio(
            db, orden_id, servicio_id, data.ejecutor_id
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(
        data=OrdenServicioItem(
            id=servicio.id,
            servicio_id=servicio.servicio_id,
            nombre=servicio.servicio.nombre,
            cantidad=servicio.cantidad,
            precio_unitario=servicio.precio_unitario,
            descuento_porcentaje=servicio.descuento_porcentaje,
            tiempo_estimado=servicio.tiempo_estimado,
            tiempo_real=servicio.tiempo_real,
            estado=servicio.estado,
            ejecutor_id=servicio.ejecutor_id,
        )
    )
