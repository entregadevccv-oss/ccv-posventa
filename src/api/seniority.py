"""
src/api/seniority.py

WHY: Endpoints REST del catálogo parametrizable de Seniority (niveles de
     experiencia + % de comisión), administrado desde Parametrización.

Responsabilidad única: endpoints HTTP de seniority.
NO hace: lógica de negocio (usa services/empleados.py::SeniorityService).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.common import ResponseEnvelope
from src.schemas.empleados import SeniorityCreate, SeniorityResponse, SeniorityUpdate
from src.services.empleados import SeniorityService

router = APIRouter()


def _requiere_admin(current_user: dict) -> None:
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden realizar esta acción",
        )


@router.get("", response_model=ResponseEnvelope[list[SeniorityResponse]])
async def listar_seniority(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    solo_activos: Annotated[bool, Query()] = False,
) -> ResponseEnvelope[list[SeniorityResponse]]:
    items = await SeniorityService.listar(db, solo_activos)
    return ResponseEnvelope(data=[SeniorityResponse.model_validate(i) for i in items])


@router.post("", response_model=ResponseEnvelope[SeniorityResponse], status_code=status.HTTP_201_CREATED)
async def crear_seniority(
    data: SeniorityCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[SeniorityResponse]:
    _requiere_admin(current_user)
    try:
        item = await SeniorityService.crear(db, data.nombre, data.porcentaje_comision)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=SeniorityResponse.model_validate(item))


@router.put("/{seniority_id}", response_model=ResponseEnvelope[SeniorityResponse])
async def actualizar_seniority(
    seniority_id: uuid.UUID,
    data: SeniorityUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[SeniorityResponse]:
    _requiere_admin(current_user)
    try:
        item = await SeniorityService.actualizar(
            db, seniority_id,
            nombre=data.nombre, porcentaje_comision=data.porcentaje_comision, activo=data.activo,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Seniority no encontrado")
    return ResponseEnvelope(data=SeniorityResponse.model_validate(item))
