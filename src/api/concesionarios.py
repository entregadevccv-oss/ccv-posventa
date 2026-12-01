"""
src/api/concesionarios.py

WHY: Endpoints REST del catálogo de concesionarios (multi-tenancy,
     Fase A del plan de multi-concesionario). Mismo patrón que
     api/bodegas.py. Admin-only: solo un administrador gestiona qué
     concesionarios existen.

Responsabilidad única: endpoints HTTP de concesionarios. NO hace: lógica
de negocio (ver services/concesionarios.py).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.common import PaginatedResponse, PaginationMeta, PaginationParams, ResponseEnvelope
from src.schemas.concesionarios import (
    ConcesionarioCreate,
    ConcesionarioListItem,
    ConcesionarioResponse,
    ConcesionarioUpdate,
)
from src.services.concesionarios import ConcesionarioService

router = APIRouter()


def _requiere_admin(current_user: dict) -> None:
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden administrar concesionarios",
        )


@router.get("/", response_model=PaginatedResponse[ConcesionarioListItem])
async def list_concesionarios(
    pagination: Annotated[PaginationParams, Depends()],
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PaginatedResponse[ConcesionarioListItem]:
    concesionarios, total = await ConcesionarioService.list_concesionarios(db, pagination)
    total_pages = (total + pagination.per_page - 1) // pagination.per_page
    return PaginatedResponse(
        data=[ConcesionarioListItem.model_validate(c) for c in concesionarios],
        meta=PaginationMeta(page=pagination.page, per_page=pagination.per_page, total=total, total_pages=total_pages),
    )


@router.get("/{concesionario_id}", response_model=ResponseEnvelope[ConcesionarioResponse])
async def get_concesionario(
    concesionario_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ConcesionarioResponse]:
    concesionario = await ConcesionarioService.get_by_id(db, concesionario_id)
    if not concesionario:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Concesionario no encontrado")
    return ResponseEnvelope(data=ConcesionarioResponse.model_validate(concesionario))


@router.post("/", response_model=ResponseEnvelope[ConcesionarioResponse], status_code=status.HTTP_201_CREATED)
async def create_concesionario(
    data: ConcesionarioCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ConcesionarioResponse]:
    _requiere_admin(current_user)
    try:
        concesionario = await ConcesionarioService.create_concesionario(db, data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=ConcesionarioResponse.model_validate(concesionario))


@router.put("/{concesionario_id}", response_model=ResponseEnvelope[ConcesionarioResponse])
async def update_concesionario(
    concesionario_id: uuid.UUID,
    data: ConcesionarioUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ConcesionarioResponse]:
    _requiere_admin(current_user)
    concesionario = await ConcesionarioService.update_concesionario(db, concesionario_id, data)
    if not concesionario:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Concesionario no encontrado")
    return ResponseEnvelope(data=ConcesionarioResponse.model_validate(concesionario))


@router.delete("/{concesionario_id}", response_model=ResponseEnvelope[dict])
async def delete_concesionario(
    concesionario_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[dict]:
    _requiere_admin(current_user)
    success = await ConcesionarioService.delete_concesionario(db, concesionario_id)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Concesionario no encontrado")
    return ResponseEnvelope(data={"message": "Concesionario eliminado exitosamente"})


@router.post("/{concesionario_id}/reactivate", response_model=ResponseEnvelope[dict])
async def reactivate_concesionario(
    concesionario_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[dict]:
    _requiere_admin(current_user)
    success = await ConcesionarioService.reactivate_concesionario(db, concesionario_id)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Concesionario no está eliminado o no existe")
    return ResponseEnvelope(data={"message": "Concesionario reactivado exitosamente"})
