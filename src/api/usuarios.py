"""
src/api/usuarios.py

WHY: Administración de usuarios del sistema — módulo de Parametrización.
     Separado de auth.py (que es para acciones sobre la sesión propia:
     login/me/change-password) porque este CRUD opera sobre CUALQUIER
     usuario y es exclusivamente admin. Reemplaza al antiguo `POST
     /auth/register`, que era público y permitía auto-asignarse is_admin
     (vulnerabilidad cerrada — ver api/auth.py).

Responsabilidad única: endpoints HTTP de administración de usuarios.
NO hace: lógica de negocio (usa services/usuarios.py), autenticación de la
sesión propia (ver api/auth.py).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.auth import to_user_response
from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.auth import UserAdminUpdate, UserCreate, UserResponse
from src.schemas.common import PaginatedResponse, PaginationMeta, PaginationParams, ResponseEnvelope
from src.services.usuarios import UsuarioService

router = APIRouter()


def _requiere_admin(current_user: dict) -> None:
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden administrar usuarios",
        )


@router.get("", response_model=PaginatedResponse[UserResponse])
async def listar_usuarios(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends()] = PaginationParams(),
) -> PaginatedResponse[UserResponse]:
    _requiere_admin(current_user)
    usuarios, total = await UsuarioService.list_usuarios(db, pagination)
    total_pages = (total + pagination.per_page - 1) // pagination.per_page
    meta = PaginationMeta(
        page=pagination.page, per_page=pagination.per_page, total=total, total_pages=total_pages
    )
    return PaginatedResponse(data=[to_user_response(u) for u in usuarios], meta=meta)


@router.post("", response_model=ResponseEnvelope[UserResponse], status_code=status.HTTP_201_CREATED)
async def crear_usuario(
    data: UserCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[UserResponse]:
    """WHY: único punto de creación de usuarios del sistema — admin-only,
    a diferencia del extinto POST /auth/register (público)."""
    _requiere_admin(current_user)
    try:
        user = await UsuarioService.create_user(db, data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=to_user_response(user))


@router.put("/{user_id}", response_model=ResponseEnvelope[UserResponse])
async def actualizar_usuario(
    user_id: uuid.UUID,
    data: UserAdminUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[UserResponse]:
    _requiere_admin(current_user)
    if str(user_id) == current_user.get("sub") and data.is_admin is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No puedes quitarte tus propios privilegios de administrador",
        )
    try:
        user = await UsuarioService.update_user(db, user_id, data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")
    return ResponseEnvelope(data=to_user_response(user))


@router.delete("/{user_id}", response_model=ResponseEnvelope[dict])
async def desactivar_usuario(
    user_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[dict]:
    _requiere_admin(current_user)
    if str(user_id) == current_user.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No puedes desactivar tu propia cuenta",
        )
    success = await UsuarioService.deactivate_user(db, user_id)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")
    return ResponseEnvelope(data={"message": "Usuario desactivado exitosamente"})


@router.post("/{user_id}/reactivar", response_model=ResponseEnvelope[dict])
async def reactivar_usuario(
    user_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[dict]:
    _requiere_admin(current_user)
    success = await UsuarioService.reactivate_user(db, user_id)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")
    return ResponseEnvelope(data={"message": "Usuario reactivado exitosamente"})
